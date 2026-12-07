#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Печатает компактную трассу миссии: шаг, инструмент, команда, начало вывода."""
import json
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
sid = sys.argv[1]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 60
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
rows = con.execute(
    "select message_id, time_created, data from part where session_id=? order by time_created",
    (sid,)).fetchall()
i = 0
for r in rows:
    try:
        d = json.loads(r["data"] or "{}")
    except Exception:
        continue
    t = d.get("type")
    if t == "text":
        txt = (d.get("text") or "").replace("\n", " ")
        if txt.strip():
            i += 1
            print("%2d TEXT  %s" % (i, txt[:160]))
    elif t == "tool":
        i += 1
        st = d.get("state") or {}
        inp = st.get("input") or {}
        cmd = inp.get("command") or json.dumps(inp, ensure_ascii=False)[:120]
        out = str(st.get("output") or "")
        print("%2d TOOL  %-8s %s" % (i, d.get("tool"), cmd.replace("\n", " ")[:120]))
        if out:
            print("        out: %s" % out.replace("\n", " ")[:150])
    if i >= limit:
        break
print("parts=%d shown=%d" % (len(rows), i))
