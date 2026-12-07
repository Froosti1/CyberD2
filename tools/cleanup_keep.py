#!/usr/bin/env python3
"""Delete test-run vulnerability rows while keeping named records.

Usage: cleanup_keep.py <keep-id> <session-to-clean> [...]
Only rows in the listed sessions are touched; kept ids are never deleted.
"""
import os
import sqlite3
import sys
import time

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
BK_DIR = "/root/backups"


def main():
    keep = sys.argv[1]
    sessions = sys.argv[2:]
    if not sessions:
        raise SystemExit("usage: cleanup_keep.py <keep-id> <session> [...]")

    os.makedirs(BK_DIR, exist_ok=True)
    bk = f"{BK_DIR}/cyberstrike-cleanup-{time.strftime('%Y%m%d-%H%M%S')}.db"
    src = sqlite3.connect(DB)
    dst = sqlite3.connect(bk)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()
    print("backup:", bk)

    con = sqlite3.connect(DB)
    cur = con.cursor()
    total = 0
    for sid in sessions:
        drop = [r[0] for r in cur.execute(
            "select id from vulnerability where session_id=? and id<>?", (sid, keep)
        ).fetchall()]
        if drop:
            cur.executemany("delete from vulnerability where id=?", [(x,) for x in drop])
            con.commit()
            total += len(drop)
            print(sid, "deleted:", len(drop))

    left = [r[0] for r in cur.execute("select id from vulnerability order by time_created").fetchall()]
    con.close()
    print("deleted_total:", total, "left:", len(left), left)


if __name__ == "__main__":
    main()
