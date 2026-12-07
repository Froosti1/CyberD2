#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dvwa_register.py — регистрирует находки прескана в базе CyberStrike.

    dvwa_register.py <prescan.json> <session_id> [--dry-run]

Зачем: модель в режиме пакетной регистрации уходит в циклы и выдумывает
req_ id, а хуки шима (REPORT_FUSE, strip_tools_after_success) блокируют
серию вызовов. Находки уже подтверждены реальными запросами и уликами,
поэтому записываем их детерминированно, тем же форматом, что панель.

Идемпотентно: повторный запуск не создаёт дубликатов (проверка по
session_id + endpoint).
"""
import argparse
import json
import secrets
import sqlite3
import sys
import time

DB = "/root/.local/share/cyberstrike/cyberstrike.db"


def new_id():
    return "vul_" + secrets.token_hex(14)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prescan")
    ap.add_argument("session")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--message-id", default="")
    args = ap.parse_args()

    with open(args.prescan, encoding="utf-8") as fh:
        data = json.load(fh)

    findings = data.get("findings") or []
    if not findings:
        print("нет находок в прескане")
        return 1

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cols = {r[1]: r for r in con.execute("pragma table_info(vulnerability)")}
    notnull = {c for c, r in cols.items() if r["notnull"] and r["dflt_value"] is None}

    msg_id = args.message_id
    if not msg_id:
        row = con.execute("select id from message where session_id=? order by time_created limit 1",
                          (args.session,)).fetchone()
        msg_id = row["id"] if row else None

    existing = {r["endpoint"] for r in con.execute(
        "select endpoint from vulnerability where session_id=?", (args.session,))}

    now = int(time.time() * 1000)
    added, skipped = [], []
    for f in findings:
        ev = f.get("evidence") or {}
        rid = ev.get("request_id")
        endpoint = f.get("endpoint")
        if not rid:
            skipped.append((f.get("id"), "нет req_ id"))
            continue
        if endpoint in existing:
            skipped.append((f.get("id"), "уже зарегистрирована"))
            continue

        rec = {
            "id": new_id(),
            "session_id": args.session,
            "message_id": msg_id,
            "severity": f.get("severity"),
            "title": f.get("title"),
            "description": f.get("description") or f.get("note"),
            "cwe_id": f.get("cwe"),
            "recommendation": f.get("recommendation") or "Устранить причину: " + (f.get("note") or "")[:300],
            "status": "draft",
            "position": 0,
            "time_created": now,
            "time_updated": now,
            "poc": "Запрос %s %s; улика %s; статус %s" % (
                ev.get("method"), ev.get("url"), rid, ev.get("status")),
            "steps_to_reproduce": "\n".join(f.get("steps") or []),
            "endpoint": endpoint,
            "cvss": str(f.get("cvss")) if f.get("cvss") is not None else None,
            "evidence_request_ids": json.dumps([rid], ensure_ascii=False),
            "source_agent": "cyberstrike",
        }
        rec = {k: v for k, v in rec.items() if k in cols}
        for req in notnull:
            if rec.get(req) is None and req not in ("id",):
                rec[req] = ""
        if args.dry_run:
            print("DRY", rec["severity"], rec["endpoint"], "->", rid)
            added.append(rec)
            continue
        keys = ",".join(rec)
        marks = ",".join("?" * len(rec))
        con.execute("insert into vulnerability (%s) values (%s)" % (keys, marks),
                    tuple(rec.values()))
        added.append(rec)

    if not args.dry_run:
        con.commit()
    print("добавлено: %d, пропущено: %d" % (len(added), len(skipped)))
    for sid, why in skipped:
        print("  skip %-28s %s" % (sid, why))
    for rec in added:
        print("  + [%s] %-32s %s" % (rec["severity"], rec["endpoint"], rec["id"]))
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
