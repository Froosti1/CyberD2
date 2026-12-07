#!/usr/bin/env python3
"""Exercise the patched acunetix_vulns and acunetix_import tools for the mission scan."""
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"

print("TARGET_ID:", ax._scan_target_id(SCAN))
res = ax.tool_vulns({"scan_id": SCAN, "limit": 300})
print(res["text"][:600])
print("...")

res = ax.tool_import({"scan_id": SCAN, "host": "wondertech.ua"})
print(res["text"])
