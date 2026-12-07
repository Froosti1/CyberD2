#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dvwa_backfill.py — проставляет req_ id находкам, у которых ингест ответил
по таймауту, но запись в базе всё-таки создалась.

    dvwa_backfill.py <prescan.json>
"""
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


def main():
    path = sys.argv[1]
    data = json.load(open(path, encoding="utf-8"))
    sid = data.get("session")
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    try:
        fixed = 0
        for f in data.get("findings", []):
            ev = f.get("evidence") or {}
            if ev.get("request_id"):
                continue
            p = norm(urlsplit(ev.get("url") or "").path)
            row = con.execute(
                "select id, normalized_path from request where session_id=? and "
                "(normalized_path=? or normalized_path=?) order by time_created desc limit 1",
                (sid, p, p + "/")).fetchone()
            if row:
                ev["request_id"] = row[0]
                ev["backfilled"] = True
                fixed += 1
                print("fix %-32s -> %s" % (p, row[0]))
            else:
                print("нет улики для %-32s" % p)
        # обновляем registration
        reg = []
        for f in data.get("findings", []):
            ev = f.get("evidence") or {}
            if not ev.get("request_id"):
                continue
            reg.append({
                "title": f["title"], "description": f["description"],
                "severity": f["severity"], "cvss_score": f["cvss"],
                "cwe_id": f["cwe"], "endpoint": f["endpoint"],
                "poc": "Запрос %s %s; улика %s" % (ev.get("method"), ev.get("url"), ev["request_id"]),
                "evidence_request_ids": [ev["request_id"]],
                "steps_to_reproduce": f["steps"],
            })
        data["registration"] = reg
        print("итого с уликой: %d из %d, добрано %d" % (len(reg), len(data.get("findings", [])), fixed))
    finally:
        con.close()
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
