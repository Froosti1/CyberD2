#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dvwa_compare.py — сравнение находок модели с эталоном прескана.

    dvwa_compare.py <prescan.json> <session_id> [--json-out file]

Эталон — блок findings прескана (детерминированные проверки, подтверждённые
реальными запросами). Проверяем:
  1. покрытие   — какие модули эталона модель зарегистрировала;
  2. точность  — есть ли у находки модели улика из этой же сессии и совпадает
                  ли путь улики с заявленным endpoint;
  3. лишнее    — находки модели вне эталона (кандидаты в ложные срабатывания);
  4. пропуски  — модули эталона, которые модель не зарегистрировала.
"""
import argparse
import json
import sqlite3
import sys
from urllib.parse import urlsplit

DB = "/root/.local/share/cyberstrike/cyberstrike.db"


def norm(p):
    p = (p or "").split("?")[0].strip()
    if not p:
        return "/"
    if not p.startswith("/"):
        p = "/" + p
    return p.rstrip("/") or "/"


def load_prescan(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def db_findings(sid):
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "select id, title, severity, cwe_id, cvss, status, endpoint, "
            "evidence_request_ids, time_created from vulnerability "
            "where session_id=? order by time_created", (sid,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()


def db_requests(sid):
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "select id, method, normalized_path, response_status from request "
            "where session_id=?", (sid,)).fetchall()
        return {r["id"]: dict(r) for r in rows}
    finally:
        con.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prescan")
    ap.add_argument("session")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    etalon = load_prescan(args.prescan)
    expected = {norm(f["endpoint"]): f for f in etalon.get("findings", [])}
    reg_expected = {norm(x["endpoint"]): x for x in etalon.get("registration", [])}
    found = db_findings(args.session)
    reqs = db_requests(args.session)

    registered = {}
    bad_evidence = []
    for v in found:
        ep = norm(v.get("endpoint") or "")
        ids = v.get("evidence_request_ids") or []
        if isinstance(ids, str):
            try:
                ids = json.loads(ids)
            except Exception:
                ids = [ids]
        ok_ev = False
        for rid in ids:
            r = reqs.get(rid)
            if not r:
                bad_evidence.append({"vuln": v["id"], "request": rid,
                                     "reason": "нет улики в этой сессии"})
                continue
            if norm(r["normalized_path"]) == ep:
                ok_ev = True
            else:
                bad_evidence.append({"vuln": v["id"], "request": rid,
                                     "reason": "путь улики %s != endpoint %s"
                                               % (r["normalized_path"], ep)})
        registered[ep] = {"vuln": v, "evidence_ok": ok_ev}

    covered = sorted(set(expected) & set(registered))
    missing = sorted(set(expected) - set(registered))
    extra = sorted(set(registered) - set(expected))

    print("=== DVWA: модель против эталона ===")
    print("эталонных модулей: %d, зарегистрировано моделью: %d"
          % (len(expected), len(registered)))
    print("покрытие: %d/%d (%.0f%%)"
          % (len(covered), len(expected), 100.0 * len(covered) / max(1, len(expected))))
    print()
    print("ЗАКРЫТО:")
    for ep in covered:
        v = registered[ep]["vuln"]
        e = expected[ep]
        mark = "ok" if registered[ep]["evidence_ok"] else "УЛИКА НЕ СХОДИТСЯ"
        sev_ok = "severity ok" if v.get("severity") == e.get("severity") else (
            "severity %s != %s" % (v.get("severity"), e.get("severity")))
        print("  %-32s %-28s %s | %s" % (ep, e["id"], mark, sev_ok))
    print()
    print("ПРОПУЩЕНО (%d):" % len(missing))
    for ep in missing:
        e = expected[ep]
        print("  %-32s %-28s [%s] %s" % (ep, e["id"], e["severity"], e["title"][:60]))
    print()
    print("ЛИШНЕЕ / вне эталона (%d):" % len(extra))
    for ep in extra:
        v = registered[ep]["vuln"]
        print("  %-32s %s [%s] %s" % (ep, v["id"], v.get("severity"), (v.get("title") or "")[:60]))
    print()
    print("ПРОБЛЕМЫ С УЛИКАМИ (%d):" % len(bad_evidence))
    for b in bad_evidence:
        print("  %s -> %s: %s" % (b["vuln"], b["request"], b["reason"]))

    summary = {
        "expected": len(expected),
        "registered": len(registered),
        "covered": len(covered),
        "missing": missing,
        "extra": extra,
        "bad_evidence": bad_evidence,
        "findings": found,
    }
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)
    return 0 if not extra and not bad_evidence and not missing else 1


if __name__ == "__main__":
    sys.exit(main())
