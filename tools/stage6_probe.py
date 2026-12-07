#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Одна сессия -> строка метрик для батча этапа 6.

Печатает TSV: req, find, report, repeat_max, reason
где reason — первая невыполненная чистота из критериев харвеста.
"""
import json
import re
import sqlite3
import sys
from collections import Counter

sys.path.insert(0, "/root")
import build_corpus_v32 as b32  # noqa: E402

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
REQ = re.compile(r"req_[A-Za-z0-9]+")
sid = sys.argv[1]

con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)

req = con.execute("select count(*) from request where session_id=?", (sid,)).fetchone()[0]
fnd = con.execute("select count(*) from vulnerability where session_id=?", (sid,)).fetchone()[0]
rep = con.execute("select count(*) from part where session_id=? and "
                  "json_extract(data,'$.tool')='report_vulnerability'", (sid,)).fetchone()[0]

rows = con.execute("select json_extract(data,'$.type'), data from part "
                   "where session_id=? order by time_created", (sid,)).fetchall()
parts = []
for ptype, raw in rows:
    try:
        parts.append((ptype, json.loads(raw)))
    except Exception:      # noqa: BLE001
        continue

cmds = []
for ptype, d in parts:
    if ptype != "tool" or d.get("tool") != "bash":
        continue
    a = (d.get("state") or {}).get("input") or {}
    c = a.get("command") if isinstance(a, dict) else ""
    if c:
        cmds.append(" ".join(str(c).split()))
repeat_max = max((cmds.count(c) for c in set(cmds)), default=0)

# ---- причина отклонения по критериям харвеста ----
schemas = b32.tool_schemas(b32.load_replay())
mission = ""
for ptype, d in parts:
    if ptype == "text":
        t = (d.get("text") or "").strip()
        if t and len(t) > 100 and not mission:
            mission = t

stored = {r[0] for r in con.execute("select id from request where session_id=?", (sid,))}
steps, blob, baddesc = 0, [], 0
for ptype, d in parts:
    if ptype != "tool":
        continue
    st = d.get("state") or {}
    if st.get("status") != "completed" or d.get("tool") not in schemas:
        continue
    if d.get("tool") == "bash":
        a = st.get("input") or {}
        if not str(a.get("description") or "").strip():
            baddesc += 1
    steps += 1
    blob.append(str(st.get("output") or ""))

joined = " ".join(blob)
nc = len(re.findall(r"code=\d{3}", joined))
ns = len(re.findall(r"size=\d+", joined))
invented = set(REQ.findall(joined)) - stored

if not mission:
    reason = "1:нет миссии"
elif baddesc:
    reason = "3:bash без desc(%d)" % baddesc
elif steps < 3:
    reason = "2:мало шагов(%d)" % steps
elif repeat_max > 2:
    reason = "4:повтор %dx" % repeat_max
elif invented:
    reason = "5:выдуман id"
elif nc < 2 or ns < 2:
    reason = "6:мало измерений(c%d,s%d)" % (nc, ns)
else:
    reason = "OK"

print("%d\t%d\t%d\t%d\t%s" % (req, fnd, rep, repeat_max, reason))
