#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Осмотр одной сессии миссии: хосты в bash, маркеры гейтов, шаги.

Запуск: python3 check_session_scope.py <session_id> [<session_id> ...]
"""
import datetime
import json
import re
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
URL_RE = re.compile(r"https?://([A-Za-z0-9._:\[\]-]+)")


def fmt(ms):
    return datetime.datetime.fromtimestamp(
        ms / 1000.0, tz=datetime.timezone.utc).strftime("%H:%M:%S")


def main():
    if len(sys.argv) < 2:
        print("нужен session_id")
        return 2
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    for sid in sys.argv[1:]:
        rows = list(con.execute(
            "select time_created, data from part where session_id=? "
            "order by time_created", (sid,)))
        print("=" * 20, sid, "частей:", len(rows))
        if not rows:
            print("  (частей ещё нет — сессия только создана)")
            continue
        print("  окно: %s - %s" % (fmt(rows[0][0]), fmt(rows[-1][0])))
        hosts = {}
        guards = []
        steps = 0
        for ms, data in rows:
            try:
                o = json.loads(data)
            except (TypeError, ValueError):
                continue
            st = o.get("state") or {}
            inp = st.get("input") or {}
            out = str(st.get("output") or "")
            if o.get("type") == "tool":
                steps += 1
                cmd = str(inp.get("command") or "")
                for h in URL_RE.findall(cmd):
                    h = h.split(":")[0].lower()
                    hosts[h] = hosts.get(h, 0) + 1
                if "SHIM_GUARD" in out or "SCOPE_DENIED" in cmd:
                    guards.append((ms, o.get("tool"), cmd[:130], out[:130]))
        print("  шагов инструментов:", steps)
        print("  хосты:", ", ".join("%s×%d" % (h, n)
                                   for h, n in sorted(hosts.items())) or "—")
        if guards:
            print("  !! маркеры гейтов:")
            for ms, tool, cmd, out in guards:
                print("     %s %s | %s" % (fmt(ms), tool, cmd.replace("\n", " ")))
                print("        out: %s" % out.replace("\n", " | "))
        else:
            print("  маркеров гейтов нет")
    return 0


if __name__ == "__main__":
    sys.exit(main())
