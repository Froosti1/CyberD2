#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Маркеры гейтов и повторные команды в одной сессии.

Запуск: python3 scan_gate_marks.py <session_id>
"""
import datetime
import json
import re
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
MARKS = ("DEDUPE", "SHIM_GUARD", "scope_gate", "SCOPE_DENIED",
         "уже сделан", "already done")


def fmt(ms):
    return datetime.datetime.fromtimestamp(
        ms / 1000.0, tz=datetime.timezone.utc).strftime("%H:%M:%S")


def norm(cmd):
    return re.sub(r"\s+", " ", cmd).strip()[:160]


def main():
    if len(sys.argv) != 2:
        print("нужен session_id")
        return 2
    sid = sys.argv[1]
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = list(con.execute(
        "select time_created, data from part where session_id=? "
        "order by time_created", (sid,)))
    cmds = []
    marks = []
    for ms, data in rows:
        try:
            o = json.loads(data)
        except (TypeError, ValueError):
            continue
        st = o.get("state") or {}
        inp = st.get("input") or {}
        out = str(st.get("output") or "")
        cmd = str(inp.get("command") or "")
        if cmd:
            cmds.append((ms, norm(cmd)))
        hit = [m for m in MARKS if m in out or m in cmd]
        if hit:
            marks.append((ms, o.get("tool"), hit, cmd, out))
    print("сессия %s: частей %d, команд %d" % (sid, len(rows), len(cmds)))
    print("--- маркеры ---")
    if not marks:
        print("нет")
    for ms, tool, hit, cmd, out in marks:
        print("%s %s %s" % (fmt(ms), tool, ",".join(hit)))
        print("   cmd: %s" % cmd.replace("\n", " ")[:200])
        print("   out: %s" % out.replace("\n", " | ")[:260])
    print("--- повторные команды ---")
    seen = {}
    for ms, c in cmds:
        seen.setdefault(c, []).append(ms)
    rep = {c: t for c, t in seen.items() if len(t) > 1}
    if not rep:
        print("нет")
    for c, t in sorted(rep.items(), key=lambda x: -len(x[1])):
        print("%dx [%s..%s] %s" % (len(t), fmt(t[0]), fmt(t[-1]), c))
    return 0


if __name__ == "__main__":
    sys.exit(main())
