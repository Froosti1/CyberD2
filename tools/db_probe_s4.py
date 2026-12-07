#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Срез БД для этапа 4: таблица request и вызовы инструментов по сессиям."""
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
con.row_factory = sqlite3.Row

print("== request: всего ==")
print(con.execute("select count(*) from request").fetchone()[0])

print("\n== request: последние 6 ==")
for r in con.execute("select id, session_id, method, normalized_path, status, "
                     "time_created from request order by time_created desc limit 6"):
    print("%-22s %-28s %-6s %-40s %-10s %s" %
          (r["id"][:22], r["session_id"][:28], r["method"],
           (r["normalized_path"] or "")[:40], r["status"], r["time_created"]))

print("\n== request: по сессиям (топ 5) ==")
for r in con.execute("select session_id, count(*) c from request group by 1 "
                     "order by c desc limit 5"):
    print("%-32s %d" % (r["session_id"], r["c"]))

for sid in sys.argv[1:]:
    print("\n== tools: %s ==" % sid)
    rows = con.execute(
        "select json_extract(data,'$.tool') t, count(*) c from part "
        "where session_id=? and json_extract(data,'$.type')='tool' "
        "group by t order by c desc", (sid,)).fetchall()
    for r in rows:
        print("  %-24s %d" % (r["t"], r["c"]))
    print("  request rows: %d" % con.execute(
        "select count(*) from request where session_id=?", (sid,)).fetchone()[0])
    print("  findings: %d" % con.execute(
        "select count(*) from vulnerability where session_id=?", (sid,)).fetchone()[0])
