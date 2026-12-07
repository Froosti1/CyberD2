#!/usr/bin/env python3
"""Resolve the mission scan target_id from the scan listing, then collect its findings."""
import collections
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"
OUT = "/root/engagements/wondertech.ua/acunetix/findings-7209c16a.json"

code, listing = ax.ax_api("/api/v1/scans?l=20")
row = next((r for r in (listing.get("scans") or []) if r.get("scan_id") == SCAN), {})
target_id = row.get("target_id")
print("target_id:", target_id, "| status:", (row.get("current_session") or {}).get("status"))

all_rows = []
page = 1
while page <= 90:
    code, data = ax.ax_api("/api/v1/vulnerabilities?l=100&p=%d" % page, timeout=90)
    rows = (data or {}).get("vulnerabilities") or []
    all_rows.extend(rows)
    if len(rows) < 100:
        break
    page += 1

mine = [r for r in all_rows if target_id and r.get("target_id") == target_id]
print("fetched=%d target_matches=%d" % (len(all_rows), len(mine)))
if all_rows:
    print("sample:", json.dumps({k: all_rows[0].get(k) for k in
                                 ("vt_name", "affects_url", "severity", "target_id",
                                  "last_seen", "status")})[:300])
if mine:
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(mine, fh, indent=1)
    print("by_severity:", dict(collections.Counter(r.get("severity") for r in mine)))
    for name, count in collections.Counter(r.get("vt_name") for r in mine).most_common(8):
        print("  %4d  %s" % (count, name))
    print("saved:", OUT)
