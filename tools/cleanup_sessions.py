#!/usr/bin/env python3
"""Keep the earliest vulnerability per given session, delete the rest.

Usage: cleanup_sessions.py <session-id> [<session-id> ...]
Backs up the database first; caller stops the panel so nothing writes mid-run.
"""
import os
import sqlite3
import sys
import time

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
BK_DIR = "/root/backups"


def main():
    sessions = sys.argv[1:]
    if not sessions:
        raise SystemExit("usage: cleanup_sessions.py <session> [...]")

    os.makedirs(BK_DIR, exist_ok=True)
    bk = f"{BK_DIR}/cyberstrike-before-dedup-{time.strftime('%Y%m%d-%H%M%S')}.db"
    src = sqlite3.connect(DB)
    dst = sqlite3.connect(bk)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()
    print("backup:", bk, os.path.getsize(bk))

    con = sqlite3.connect(DB)
    cur = con.cursor()
    total = 0
    for sid in sessions:
        rows = cur.execute(
            "select id from vulnerability where session_id=? order by time_created", (sid,)
        ).fetchall()
        if len(rows) <= 1:
            print(sid, "rows:", len(rows), "nothing to delete")
            continue
        keep = rows[0][0]
        drop = [r[0] for r in rows[1:]]
        cur.executemany("delete from vulnerability where id=?", [(x,) for x in drop])
        con.commit()
        total += len(drop)
        print(sid, "kept:", keep, "deleted:", len(drop))

    left = cur.execute("select count(*) from vulnerability").fetchone()[0]
    con.close()
    print("deleted_total:", total, "left:", left)


if __name__ == "__main__":
    main()
