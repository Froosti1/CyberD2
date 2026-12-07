#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка: что именно делала модель v26 и были ли у неё маркеры."""
import json
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
sid = sys.argv[1]
con = sqlite3.connect(DB)
rows = con.execute(
    "select data from part where session_id=? order by time_created", (sid,)
).fetchall()

tot = evid = imp = 0
exec_samples = []
samples = []
for (raw,) in rows:
    try:
        d = json.loads(raw)
    except Exception:  # noqa: BLE001
        continue
    if d.get("type") != "tool":
        continue
    tool = d.get("tool")
    if isinstance(tool, dict):
        tool = tool.get("name")
    if tool != "bash":
        continue
    st = d.get("state") or {}
    inp = st.get("input") or {}
    if str(inp.get("description") or "").startswith("shim:"):
        continue
    cmd = str(inp.get("command") or "")
    out = str(st.get("output") or "")
    tot += 1
    if "[EVID" in out:
        evid += 1
        if len(samples) < 3:
            samples.append(out[:300].replace("\n", " | "))
    if "impact=" in out:
        imp += 1
    if "exec" in cmd and len(exec_samples) < 4:
        exec_samples.append((cmd[:220].replace("\n", " "),
                             out[:300].replace("\n", " | ")))

print("своих bash-вызовов: %d, с [EVID: %d, с impact=: %d" % (tot, evid, imp))
print()
for c, o in exec_samples:
    print("CMD:", c)
    print("OUT:", o)
    print()
if samples:
    print("=== примеры вывода с уликой ===")
    for s in samples:
        print("·", s)
