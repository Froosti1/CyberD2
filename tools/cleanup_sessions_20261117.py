#!/usr/bin/env python3
"""Delete empty test sessions created during UI probing, keeping real work untouched."""
import json
import ssl
import sys
import time
import urllib.request

import psh2

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
SQL = ("select s.id from session s where coalesce(s.title,'') like 'New session - 2026-11-17%' "
       "and not exists (select 1 from part p where p.session_id = s.id) ")
MANUAL = ["ses_e17467420ffeEw69vraCr3Gipw", "ses_e17421f28ffeR1BhNaEXe3dd94",
          "ses_e17889995ffeSGpUEhyxVcZCx7", "ses_e174590a9ffeMRm7iKPfvE6qSe"]


def delete(sid):
    req = urllib.request.Request(
        psh2.PANEL + "/session/" + sid, method="DELETE",
        headers={"Authorization": "Basic " + psh2.TOKEN})
    with urllib.request.urlopen(req, timeout=60, context=psh2.CTX) as resp:
        return resp.status


def main():
    ids = []
    for attempt in range(3):
        try:
            out = psh2.run('sqlite3 %s "%s"' % (DB, SQL), timeout=90)
            ids = [line.strip() for line in out.splitlines() if line.strip().startswith("ses_")]
            break
        except Exception as exc:
            print("query attempt %d: %s" % (attempt + 1, str(exc)[:160]))
            time.sleep(5)
    print("EMPTY_CANDIDATES:", len(ids))
    targets = list(dict.fromkeys(ids + MANUAL))
    ok = 0
    for sid in targets:
        try:
            status = delete(sid)
            ok += 1
            print("deleted", sid, status)
        except Exception as exc:
            print("delete failed", sid, str(exc)[:120])
        time.sleep(1)
    print("deleted_total=%d of %d" % (ok, len(targets)))


if __name__ == "__main__":
    main()
