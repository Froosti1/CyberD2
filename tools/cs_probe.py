#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Быстрый срез по сессии миссии: вызовы инструментов, ошибки бюджета, находки."""
import json
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
sid = sys.argv[1]
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

rows = con.execute(
    "select message_id, time_created, data from part where session_id=? order by time_created",
    (sid,)).fetchall()

tools, flags, last = {}, [], []
for r in rows:
    try:
        d = json.loads(r["data"] or "{}")
    except Exception:
        continue
    blob = json.dumps(d, ensure_ascii=False)
    for mark in ("OVER_BUDGET", "HARD_STOP_DROP", "RECOVER_THINKING", "incomplete GLM"):
        if mark in blob:
            flags.append((r["time_created"], mark))
    if d.get("type") == "tool":
        name = d.get("tool") or "?"
        tools[name] = tools.get(name, 0) + 1
        out = (d.get("state") or {}).get("output") or d.get("output") or ""
        last.append((r["time_created"], name, str(out)[:110].replace("\n", " ")))

print("parts=%d tools=%s" % (len(rows), tools))
print("flags=%s" % (flags[:8] or "none"))
for t, n, o in last[-5:]:
    print("  %s %-20s %s" % (t, n, o))

for tbl, q in (("finding", "select id, title, severity, status, time_created from finding where session_id=? order by time_created"),
               ("finding", "select id, title, severity from finding order by time_created desc limit 3")):
    try:
        fr = con.execute(q, (sid,)).fetchall()
        if fr:
            print("findings for session:", [tuple(x) for x in fr])
            break
    except Exception as exc:
        print("finding query failed:", exc)
