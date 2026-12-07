#!/usr/bin/env python3
"""Generate the Acunetix PDF report for the mission scan."""
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"
try:
    res = ax.tool_report({"scan_id": SCAN, "host": "wondertech.ua", "format": "pdf", "timeout": 420})
    print(res["text"])
except Exception as exc:
    print("REPORT_ERROR:", str(exc)[:400])
