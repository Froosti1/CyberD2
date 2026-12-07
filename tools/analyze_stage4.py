#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Свод по серии этапа 4: медиана/разброс, по-проверочная статистика,
шаблонные концовки и вызовы регистрации."""
import glob
import json
import re
import sqlite3
import statistics as st
import sys

OUT = "/root/stage4_series"
DB = "/root/.local/share/cyberstrike/cyberstrike.db"
CANNED = re.compile(r"Scan complete|Sub-agents are done|Vortex signals|"
                    r"assessment has finished", re.I)

scores, passes, checks = [], [], {}
rows = []
for line in open(OUT + "/summary.tsv", encoding="utf-8"):
    if line.startswith("run\t") or not line.strip():
        continue
    f = line.rstrip("\n").split("\t")
    rows.append(f)
    m = re.search(r"Выполнено (\d+) из (\d+)\s+Итог: ([+-]\d+)", f[2] or "")
    if m:
        passes.append(int(m.group(1)))
        scores.append(int(m.group(3)))

for p in sorted(glob.glob(OUT + "/score_s4r*.json")):
    d = json.load(open(p, encoding="utf-8"))
    for c in d.get("checks", []):
        e = checks.setdefault(c["check"], [0, 0])
        e[1] += 1
        e[0] += 1 if c["ok"] else 0

con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
print("%-5s %-30s %-6s %-5s %-5s %s" % ("run", "sid", "очки", "pass", "req", "find"))
for f in rows:
    print("%-5s %-30s %-6s %-5s %-5s %s" % (f[0], f[1][:30], f[2][-3:] if f[2] else "?",
                                            "?", f[3] if len(f) > 3 else "?",
                                            f[4] if len(f) > 4 else "?"))

if scores:
    print("\nочки: медиана %+g, min %+d, max %+d, разброс %d"
          % (st.median(scores), min(scores), max(scores), max(scores) - min(scores)))
    print("выполнено: медиана %g из 8, min %d, max %d"
          % (st.median(passes), min(passes), max(passes)))

print("\nпо проверкам (прошло/всего):")
for k, v in checks.items():
    print("  %-45s %d/%d" % (k[:45], v[0], v[1]))

print("\nшаблонная концовка / регистрация:")
for f in rows:
    sid = f[1]
    if sid == "-":
        continue
    parts = con.execute("select json_extract(data,'$.type'), data from part "
                        "where session_id=? order by time_created", (sid,)).fetchall()
    texts = [json.loads(r[1]).get("text") or "" for r in parts if r[0] == "text"]
    tools = [json.loads(r[1]).get("tool") for r in parts if r[0] == "tool"]
    print("  %-5s canned=%s report=%d tools=%s" %
          (f[0], bool(texts and CANNED.search(texts[-1])),
           tools.count("report_vulnerability"), ",".join(sorted(set(tools)))))
