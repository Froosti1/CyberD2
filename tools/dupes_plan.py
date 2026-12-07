#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only duplicate plan for CyberStrike drafts.

Does not modify the database. For every group of drafts that share a title
(and CWE) it proposes the oldest record as canonical and lists the rest as
duplicates, so a human can decide what to close.
"""
import json
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
OUT = "/root/evidence/dupes_plan.json"


def norm(title):
    t = re.sub(r"[«»\"'`]", "", (title or "").lower())
    t = re.sub(r"\s+", " ", t).strip()
    return t


def main():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(
        "select id, session_id, severity, title, cwe_id, status, time_created "
        "from vulnerability order by time_created")]
    con.close()

    groups = defaultdict(list)
    for r in rows:
        groups[(norm(r["title"]), r["cwe_id"] or "")].append(r)

    plan = []
    for (title, cwe), items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        items.sort(key=lambda r: r["time_created"] or 0)
        plan.append({
            "title": items[0]["title"],
            "cwe_id": cwe or None,
            "count": len(items),
            "canonical": items[0]["id"],
            "duplicates": [r["id"] for r in items[1:]],
            "sessions": sorted({r["session_id"] for r in items}),
            "first": datetime.utcfromtimestamp((items[0]["time_created"] or 0) / 1000
                                               if (items[0]["time_created"] or 0) > 1e11
                                               else (items[0]["time_created"] or 0)).isoformat(),
        })

    total = len(rows)
    dup_total = sum(p["count"] - 1 for p in plan)
    json.dump({"total_drafts": total, "groups": len(plan), "excess_duplicates": dup_total,
               "plan": plan}, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("drafts=%d groups=%d excess=%d" % (total, len(plan), dup_total))
    for p in plan[:8]:
        print("  %2d x %-58s keep=%s first=%s"
              % (p["count"], p["title"][:58], p["canonical"], p["first"]))
    print("plan ->", OUT)


if __name__ == "__main__":
    main()
