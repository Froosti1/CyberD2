#!/usr/bin/env python3
"""Show the most recent parts of a CyberStrike session from the host database."""
import sys
import time

import psh2

sid = sys.argv[1] if len(sys.argv) > 1 else open("/home/user/mission_session_id.txt").read().strip()
limit = sys.argv[2] if len(sys.argv) > 2 else "14"
kind = sys.argv[3] if len(sys.argv) > 3 else ""
db = "/root/.local/share/cyberstrike/cyberstrike.db"
where = "session_id='%s'" % sid
if kind:
    where += " and json_extract(data,'$.type')='%s'" % kind
sql = ("select time_created, json_extract(data,'$.type'), coalesce(json_extract(data,'$.tool'),''), "
       "coalesce(json_extract(data,'$.state.status'),''), "
       "substr(replace(coalesce(json_extract(data,'$.text'),json_extract(data,'$.state.error'),''),char(10),' '),1,110) "
       "from part where %s order by time_created desc limit %s;" % (where, limit))
cmd = "sqlite3 %s \"%s\"" % (db, sql)
for attempt in range(4):
    try:
        print("SESSION:", sid)
        print(psh2.run(cmd, timeout=120))
        break
    except Exception as exc:
        print("attempt %d: %s" % (attempt + 1, str(exc)[:180]))
        time.sleep(6)
