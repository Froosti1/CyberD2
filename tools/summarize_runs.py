#!/usr/bin/env python3
"""Summarize acceptance runs: tool calls per tool, findings, exit code."""
import glob
import json
import re
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect(DB)

rows = []
for path in sorted(glob.glob("/root/one_*.log") + glob.glob("/root/accept_*.log")):
    text = open(path, encoding="utf-8", errors="replace").read().replace("\r", "\n")
    sid = re.search(r"ses_[A-Za-z0-9]+", text)
    tag = re.search(r"TAG=([A-Za-z0-9_]+)", text)
    model = re.search(r"MODEL=([^\s]+)", text)
    exit_m = re.search(r"EXIT=(\d+)", text)
    if not sid:
        continue
    counts = {}
    for d, in con.execute(
            "select data from part where session_id=? and json_extract(data,'$.type')='tool'",
            (sid.group(0),)):
        tool = json.loads(d).get("tool") or "?"
        counts[tool] = counts.get(tool, 0) + 1
    findings = con.execute("select count(*) from vulnerability where session_id=?",
                           (sid.group(0),)).fetchone()[0]
    total = sum(counts.values())
    tools = ",".join("%s:%d" % (k, v) for k, v in sorted(counts.items(), key=lambda x: -x[1]))
    rows.append((tag.group(1) if tag else path, model.group(1) if model else "?",
                 total, tools, findings, exit_m.group(1) if exit_m else "-", sid.group(0)))

print("%-9s %-26s %5s %-28s %5s %4s" % ("tag", "model", "calls", "by tool", "find", "exit"))
for r in rows:
    print("%-9s %-26s %5d %-28s %5d %4s" % (r[0], r[1].replace("glm-4.7-flash-ft:", ""),
                                            r[2], r[3][:28], r[4], r[5]))
