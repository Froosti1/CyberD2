#!/usr/bin/env python3
"""Final collection for the completed wondertech scan: import findings and build the PDF."""
import collections
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"
code, scan = ax.ax_api("/api/v1/scans/%s" % SCAN)
sess = scan.get("current_session") or {}
print("scan_status:", sess.get("status"))
print("severity_counts:", sess.get("severity_counts"))
print("start:", sess.get("start_date"), "end:", sess.get("end_date"))

res = ax.tool_import({"scan_id": SCAN, "host": "wondertech.ua"})
print(res["text"])

target = ax._scan_target_id(SCAN)
rows = ax._collect_vulns(target, limit=5000)
print("collected:", len(rows))
print("by_severity:", dict(collections.Counter(r.get("severity") for r in rows)))
print("unique_urls:", len({r.get("affects_url") for r in rows}))
print("unique_url_param:", len({(r.get("affects_url"), r.get("affects_detail")) for r in rows}))

print("---REPORT---")
try:
    out = ax.tool_report({"scan_id": SCAN, "host": "wondertech.ua", "format": "pdf", "timeout": 600})
    print(out["text"])
except Exception as exc:
    print("REPORT_ERROR:", str(exc)[:400])
