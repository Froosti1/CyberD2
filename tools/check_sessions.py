#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Report panel sessions that still have tool parts in a running state.

A session row in SQLite is history, not a live process — this checks the part
status so "running mission" is not confused with "old record".
"""
import json
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

tot = {
    "sessions": con.execute("select count(*) from session").fetchone()[0],
    "findings": con.execute("select count(*) from vulnerability").fetchone()[0],
    "requests": con.execute("select count(*) from request").fetchone()[0],
}
print("TOTALS:", tot)

rows = con.execute(
    "select session_id, count(*) c from part "
    "where json_extract(data,'$.state.status') in ('running','pending') "
    "group by session_id"
).fetchall()

if rows:
    print("STUCK SESSIONS:")
    for r in rows:
        print(f"  {r['session_id'][:28]}  parts={r['c']}")
else:
    print("STUCK SESSIONS: none")

last = con.execute(
    "select json_extract(data,'$.state.error') e from part "
    "where json_extract(data,'$.tool')='report_vulnerability' "
    "and json_extract(data,'$.state.error') is not null "
    "order by rowid desc limit 3"
).fetchall()
print("LAST REPORT ERRORS:")
for r in last:
    print("  ", (r["e"] or "")[:70])

con.close()
