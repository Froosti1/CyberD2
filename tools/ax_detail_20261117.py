#!/usr/bin/env python3
"""Print progress fields of the running wondertech scan."""
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"
code, data = ax.ax_api("/api/v1/scans/%s" % SCAN)
sess = data.get("current_session") or {}
keep = {k: sess.get(k) for k in ("status", "progress", "threat", "start_date", "end_date",
                                 "scan_session_statistics", "event_counts", "current_speed",
                                 "requests", "aborted_reason") if k in sess}
print("http", code)
print(json.dumps(keep, indent=1)[:1200])
print("TOP_KEYS:", list(data.keys())[:12])
