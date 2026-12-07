#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Полный дамп текстов и tool-вызовов сессии (без обрезки текста)."""
import json
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
sid = sys.argv[1]
only_last = int(sys.argv[2]) if len(sys.argv) > 2 else 0
con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
rows = con.execute(
    "select data from part where session_id=? order by time_created", (sid,)
).fetchall()
if only_last:
    rows = rows[-only_last:]
for (raw,) in rows:
    d = json.loads(raw)
    t = d.get("type")
    if t == "tool":
        st = d.get("state") or {}
        inp = st.get("input") or {}
        print("=== [tool %s] input=%s" % (d.get("tool"), json.dumps(inp, ensure_ascii=False)[:800]))
        print("--- output: %s" % str(st.get("output") or "")[:800])
    elif t == "text":
        print("=== [text]")
        print(str(d.get("text") or ""))
    elif t == "reasoning":
        print("=== [reasoning] %s" % str(d.get("text") or "")[:400])
    else:
        print("=== [%s] %s" % (t, str(raw)[:200]))
