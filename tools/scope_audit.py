#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Аудит ложных срабатываний гейта scope на реальных bash-вызовах.

Берёт команды из базы панели (part.data -> tool bash), прогоняет через
_hosts_in_cmd() из пропатченной копии шима и показывает, какие вызовы гейт
заблокировал бы при заданном scope. Цель — убедиться, что блокируются только
реальные выходы за scope, а не безобидные команды (grep, sed, ls с точками).

Запуск:
  python3 scope_audit.py --db /tmp/cs_audit.db --shim /tmp/shim_scope_copy.py \
      --scope 127.0.0.1 --since 2026-12-01 --show 40
"""
import argparse
import importlib.util
import json
import os
import re
import sqlite3
import sys
import time


def load_shim(path, scope_file):
    os.environ["SHIM_SCOPE_FILE"] = scope_file
    spec = importlib.util.spec_from_file_location("shim_scope_audit", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def iter_commands(db, since_ts, sessions=()):
    con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    sql = ("select session_id, time_created, data from part "
           "where data like '%\"bash\"%' and time_created >= ?")
    args = [since_ts]
    if sessions:
        sql += " and session_id in (%s)" % ",".join("?" * len(sessions))
        args.extend(sessions)
    sql += " order by time_created"
    cur = con.execute(sql, args)
    for sid, ts, data in cur:
        try:
            d = json.loads(data)
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        if d.get("tool") != "bash" and (d.get("type") or "") != "tool":
            pass
        st = d.get("state") or {}
        inp = st.get("input") if isinstance(st, dict) else None
        if not isinstance(inp, dict):
            inp = d.get("input") if isinstance(d.get("input"), dict) else None
        if not isinstance(inp, dict):
            continue
        cmd = inp.get("command")
        if not isinstance(cmd, str) or not cmd.strip():
            continue
        yield sid, ts, cmd
    con.close()


def count_tool_parts(db, since_ts, sessions=()):
    """Сколько всего tool-частей в базе: проверка полноты выборки."""
    con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    sql = ("select session_id, count(*) from part "
           "where data like '%\"type\":\"tool\"%' and time_created >= ?")
    args = [since_ts]
    if sessions:
        sql += " and session_id in (%s)" % ",".join("?" * len(sessions))
        args.extend(sessions)
    sql += " group by session_id"
    rows = dict(con.execute(sql, args).fetchall())
    con.close()
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="/tmp/cs_audit.db")
    ap.add_argument("--shim", default="/tmp/shim_scope_copy.py")
    ap.add_argument("--scope", default="127.0.0.1")
    ap.add_argument("--since", default="2026-12-01")
    ap.add_argument("--show", type=int, default=40)
    ap.add_argument("--sessions", default="")
    a = ap.parse_args()

    scope_file = "/tmp/audit_scope_allow.txt"
    with open(scope_file, "w", encoding="utf-8") as fh:
        fh.write(a.scope.replace(",", "\n") + "\n")

    # time_created в базе панели — миллисекунды
    since_ts = int(time.mktime(time.strptime(a.since, "%Y-%m-%d"))) * 1000
    sessions = [s.strip() for s in a.sessions.split(",") if s.strip()]
    m = load_shim(a.shim, scope_file)
    scope = m._scope_hosts()
    print("scope:", sorted(scope), "| файл:", scope_file)

    total = 0
    denied = []
    host_hits = {}
    per_sid = {}
    for sid, ts, cmd in iter_commands(a.db, since_ts, sessions):
        total += 1
        per_sid[sid] = per_sid.get(sid, 0) + 1
        hosts = m._hosts_in_cmd(cmd)
        for h in hosts:
            host_hits[h] = host_hits.get(h, 0) + 1
        bad = sorted(h for h in hosts
                     if h not in scope and not m._is_loopback(h))
        if bad:
            denied.append((ts, sid, bad, cmd))

    print("всего bash-вызовов с %s: %d" % (a.since, total))
    print("заблокировал бы: %d (%.1f%%)" % (
        len(denied), 100.0 * len(denied) / max(total, 1)))
    tool_parts = count_tool_parts(a.db, since_ts, sessions)
    if tool_parts:
        print("\nполнота выборки (tool-части / разобрано как bash):")
        for sid, n in sorted(tool_parts.items()):
            print("  %-28s %3d / %3d" % (sid[:28], n, per_sid.get(sid, 0)))
    print("\nтоп хостов в командах:")
    for h, n in sorted(host_hits.items(), key=lambda x: -x[1])[:25]:
        mark = "" if (h in scope or m._is_loopback(h)) else "  <-- ВНЕ SCOPE"
        print("  %-32s %4d%s" % (h, n, mark))

    print("\nпримеры блокировок (последние %d):" % a.show)
    for ts, sid, bad, cmd in denied[-a.show:]:
        when = time.strftime("%d.%m %H:%M", time.localtime(ts / 1000.0))
        print("  [%s] %s  sid=%s" % (when, ",".join(bad), sid[:16]))
        print("      %s" % cmd.replace("\n", " ")[:220])

    return 0


if __name__ == "__main__":
    sys.exit(main())
