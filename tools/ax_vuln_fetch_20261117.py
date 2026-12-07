#!/usr/bin/env python3
"""Fetch all Acunetix vulnerabilities and keep the ones belonging to the mission scan."""
import collections
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"
OUT = "/root/engagements/wondertech.ua/acunetix/findings-7209c16a.json"

all_rows = []
page = 1
while page <= 60:
    path = "/api/v1/vulnerabilities?l=100&p=%d" % page
    code, data = ax.ax_api(path, timeout=90)
    rows = (data or {}).get("vulnerabilities") or []
    if not rows:
        break
    all_rows.extend(rows)
    if len(rows) < 100:
        break
    page += 1

print("total_fetched=%d pages=%d" % (len(all_rows), page))
if all_rows:
    print("sample_keys:", sorted(all_rows[0].keys())[:18])
    print("sample_scan_field:", all_rows[0].get("scan_id"), "|", all_rows[0].get("scan_session_id"))

mine = [r for r in all_rows if r.get("scan_id") == SCAN]
print("scan_matches=%d" % len(mine))
if not mine:
    ids = collections.Counter(r.get("scan_id") for r in all_rows)
    print("scan_ids_present:", list(ids.items())[:6])

if mine:
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(mine, fh, indent=1)
    by_name = collections.Counter(r.get("vt_name") for r in mine)
    by_sev = collections.Counter(r.get("severity") for r in mine)
    print("by_severity:", dict(by_sev))
    for name, count in by_name.most_common(6):
        print("  %4d  %s" % (count, name))
    print("saved:", OUT)
