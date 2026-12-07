#!/usr/bin/env python3
"""Refresh imported findings for the running wondertech scan."""
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"
print("target_id:", ax._scan_target_id(SCAN))
print(ax.tool_import({"scan_id": SCAN, "host": "wondertech.ua"})["text"])

rows = ax._collect_vulns(ax._scan_target_id(SCAN), limit=5000)
print("collected:", len(rows))
print("severity:", {s: sum(1 for r in rows if r.get("severity") == s) for s in ("high", "medium", "low", "info")})
print("unique_urls:", len({r.get("affects_url") for r in rows}))
