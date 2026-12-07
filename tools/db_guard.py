#!/usr/bin/env python3
"""Deterministic duplicate guard at the database level.

Shim-side guards fail because Ollama streams the tool name in one chunk and the
arguments in others, and parallel calls may start before any row exists. A
BEFORE INSERT trigger sees the committed state, so it cannot be raced.

Rule: a second vulnerability in the same session within 10 minutes aborts with a
clear message. Different sessions (deliberate separate missions) are unaffected.

Modes:
  install  - back up DB, create trigger, self-test, rollback the test row
  status   - show triggers
"""
import os
import sqlite3
import sys
import time

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
BK_DIR = "/root/backups"
TRIGGER = "trg_vuln_session_guard"

DDL = """
CREATE TRIGGER IF NOT EXISTS trg_vuln_session_guard
BEFORE INSERT ON vulnerability
WHEN EXISTS (
    SELECT 1 FROM vulnerability v
    WHERE v.session_id = NEW.session_id
      AND NEW.time_created - v.time_created < 600000
)
BEGIN
    SELECT RAISE(ABORT, 'duplicate registration: this session already has a finding');
END
"""


def backup():
    os.makedirs(BK_DIR, exist_ok=True)
    path = f"{BK_DIR}/cyberstrike-pre-trigger-{time.strftime('%Y%m%d-%H%M%S')}.db"
    src = sqlite3.connect(DB)
    dst = sqlite3.connect(path)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()
    return path


def install():
    print("backup:", backup())
    con = sqlite3.connect(DB)
    con.executescript(DDL)
    con.commit()

    row = con.execute(
        "select session_id, id from vulnerability order by time_created desc limit 1"
    ).fetchone()
    if not row:
        print("no rows to test against")
        con.close()
        return

    sid, vid = row
    now = int(time.time() * 1000)
    try:
        con.execute("BEGIN")
        con.execute(
            "insert into vulnerability (id, session_id, severity, title, description,"
            " status, position, time_created, time_updated) values (?,?,?,?,?,?,?,?,?)",
            ("vul_guardtest", sid, "high", "guard self-test", "guard self-test",
             "draft", 999, now, now),
        )
        con.rollback()
        print("SELF-TEST FAILED: second insert was accepted")
    except sqlite3.IntegrityError as exc:
        con.rollback()
        print("SELF-TEST OK, blocked:", str(exc)[:90])
    finally:
        con.close()


def status():
    con = sqlite3.connect(DB)
    for name, sql in con.execute(
        "select name, sql from sqlite_master where type='trigger'"
    ):
        print(name, "|", (sql or "")[:120].replace("\n", " "))
    con.close()


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    install() if mode == "install" else status()
