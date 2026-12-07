#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Close the 15 duplicate XSS drafts by linking them to the canonical finding.

Why not delete
--------------
The table already has a `duplicate_of` column. Linking is the intended way to
record "this is the same issue": nothing is destroyed, the panel can still show
history, and the action is reversible with one UPDATE setting the column back
to NULL. Deleting rows would also orphan the evidence request ids that point at
those sessions.

The canonical row is `vul_1f792d0d5001tWeOyLa2okY25L` (first occurrence,
20.11 06:09 UTC). The plan file was built earlier; this script re-checks every
id against the database before touching anything, so a stale id is reported
instead of silently skipped.

Usage:
    close_dupes.py --plan /root/evidence/dupes_plan.json [--apply]
"""
import argparse
import datetime
import json
import shutil
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default="/root/evidence/dupes_plan.json")
    ap.add_argument("--db", default=DB)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    plan = json.load(open(a.plan, encoding="utf-8"))
    group = next((g for g in plan["plan"] if g["duplicates"]), None)
    if not group:
        print("в плане нет групп с дублями")
        return 1
    canonical, dupes = group["canonical"], list(group["duplicates"])

    con = sqlite3.connect(a.db, timeout=30)
    con.row_factory = sqlite3.Row
    existing = {r["id"]: dict(r) for r in con.execute(
        "select id, title, status, duplicate_of, session_id from vulnerability")}

    print("канон: %s — %s" % (canonical, existing.get(canonical, {}).get("title", "НЕТ В БАЗЕ")))
    if canonical not in existing:
        print("канон отсутствует — операция отменена")
        return 1

    to_close, missing, already = [], [], []
    for vid in dupes:
        row = existing.get(vid)
        if row is None:
            missing.append(vid)
        elif row["duplicate_of"] == canonical:
            already.append(vid)
        else:
            to_close.append(vid)

    print("к закрытию: %d, уже закрыто: %d, отсутствует: %d"
          % (len(to_close), len(already), len(missing)))
    for vid in missing:
        print("  нет в базе:", vid)

    if not a.apply:
        for vid in to_close:
            print("  would set duplicate_of=%s for %s (%s)"
                  % (canonical, vid, existing[vid]["title"][:50]))
        print("dry run: база не изменена (добавьте --apply)")
        con.close()
        return 0

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = a.db + ".bak-dupes-" + stamp
    src = sqlite3.connect(a.db)
    dst = sqlite3.connect(backup)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()
    print("резервная копия: %s" % backup)

    now_ms = int(datetime.datetime.now().timestamp() * 1000)
    with con:
        closed = 0
        for vid in to_close:
            con.execute(
                "update vulnerability set duplicate_of=?, time_updated=? where id=?",
                (canonical, now_ms, vid))
            closed += 1
    con.close()
    print("закрыто дублей: %d" % closed)

    con = sqlite3.connect("file:%s?mode=ro" % a.db, uri=True)
    total = con.execute("select count(*) from vulnerability").fetchone()[0]
    linked = con.execute("select count(*) from vulnerability where duplicate_of=?",
                         (canonical,)).fetchone()[0]
    standalone = con.execute(
        "select count(*) from vulnerability where duplicate_of is null").fetchone()[0]
    print("итог: всего %d, привязано к канону %d, самостоятельных %d"
          % (total, linked, standalone))
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
