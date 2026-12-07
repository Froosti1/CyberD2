#!/usr/bin/env python3
"""Fetch Acunetix findings for the mission target and summarize them."""
import collections
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"
OUT = "/root/engagements/wondertech.ua/acunetix/findings-7209c16a.json"

code, scan = ax.ax_api("/api/v1/scans/%s" % SCAN)
target_id = (scan.get("target") or {}).get("target_id")
print("scan_target_id:", target_id, "| status:", (scan.get("current_session") or {}).get("status"))

filtered_status = None
try:
    code, data = ax.ax_api("/api/v1/vulnerabilities?target_id=%s&l=5" % target_id)
    rows = (data or {}).get("vulnerabilities") or []
    filtered_status = "http %s rows=%d" % (code, len(rows))
except Exception as exc:
    filtered_status = str(exc)[:120]
print("server_side_target_filter:", filtered_status)

all_rows = []
page = 1
while page <= 70:
    code, data = ax.ax_api("/api/v1/vulnerabilities?l=100&p=%d" % page, timeout=90)
    rows = (data or {}).get("vulnerabilities") or []
    all_rows.extend(rows)
    if len(rows) < 100:
        break
    page += 1

mine = [r for r in all_rows if r.get("target_id") == target_id]
print("fetched=%d target_matches=%d" % (len(all_rows), len(mine)))
if mine:
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(mine, fh, indent=1)
    print("by_severity:", dict(collections.Counter(r.get("severity") for r in mine)))
    for name, count in collections.Counter(r.get("vt_name") for r in mine).most_common(8):
        print("  %4d  %s" % (count, name))
    urls = collections.Counter(r.get("affects_url") for r in mine)
    for url, count in urls.most_common(5):
        print("  url %s  x%d" % (url, count))
    print("saved:", OUT)
