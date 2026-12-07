#!/usr/bin/env python3
"""Delete leftover sessions created by one-shot shell API calls (2 synthetic parts)."""
import time
import urllib.request

import psh2

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
SQL = ("select s.id from session s where "
       "(select count(*) from part p where p.session_id=s.id) = 2 "
       "and (select count(*) from part p where p.session_id=s.id "
       "     and json_extract(p.data,'$.type')='tool' and json_extract(p.data,'$.tool')='bash') = 1 "
       "and (select count(*) from part p where p.session_id=s.id "
       "     and coalesce(json_extract(p.data,'$.synthetic'),0)=1) = 1")


def delete(sid):
    req = urllib.request.Request(psh2.PANEL + "/session/" + sid, method="DELETE",
                                 headers={"Authorization": "Basic " + psh2.TOKEN})
    with urllib.request.urlopen(req, timeout=60, context=psh2.CTX) as resp:
        return resp.status


ids = []
for attempt in range(3):
    try:
        out = psh2.run('sqlite3 %s "%s"' % (DB, SQL), timeout=90)
        ids = [line.strip() for line in out.splitlines() if line.strip().startswith("ses_")]
        break
    except Exception as exc:
        print("query attempt %d: %s" % (attempt + 1, str(exc)[:150]))
        time.sleep(5)

print("candidates:", len(ids))
ok = 0
for sid in ids:
    try:
        delete(sid)
        ok += 1
    except Exception as exc:
        print("delete failed", sid, str(exc)[:100])
    time.sleep(0.3)
print("deleted=%d" % ok)
