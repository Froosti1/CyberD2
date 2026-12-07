#!/usr/bin/env python3
"""Collect all Acunetix findings using cursor pagination and group them by target."""
import collections
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN_TARGET = "b2c7f100-dd3c-4a11-8fc4-9ca3653dd32b"
OUT = "/root/engagements/wondertech.ua/acunetix/findings-7209c16a.json"

rows_all = []
cursor = None
for _ in range(40):
    path = "/api/v1/vulnerabilities?l=100" + ("&c=" + cursor if cursor else "")
    code, data = ax.ax_api(path, timeout=90)
    batch = (data or {}).get("vulnerabilities") or []
    rows_all.extend(batch)
    page = (data or {}).get("pagination") or {}
    cursors = page.get("cursors") or []
    nxt = cursors[1] if len(cursors) > 1 else None
    if not batch or not nxt or nxt == cursor:
        break
    cursor = nxt

print("fetched=%d unique=%d" % (len(rows_all), len({r.get("vuln_id") for r in rows_all})))
by_target = collections.Counter(r.get("target_id") for r in rows_all)
for target, count in by_target.most_common(6):
    print("  target %s -> %d" % (target, count))

mine = [r for r in rows_all if r.get("target_id") == SCAN_TARGET]
print("mission_target_matches=%d" % len(mine))
if mine:
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(mine, fh, indent=1)
    print("by_severity:", dict(collections.Counter(r.get("severity") for r in mine)))
    for name, count in collections.Counter(r.get("vt_name") for r in mine).most_common(8):
        print("  %4d  %s" % (count, name))
    print("saved:", OUT)
