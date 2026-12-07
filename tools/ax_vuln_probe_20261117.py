#!/usr/bin/env python3
"""Probe which Acunetix query returns findings for a running scan."""
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "7209c16a-794b-4f25-8f5f-4f189127252a"
PATHS = [
    "/api/v1/vulnerabilities?scan_id=%s&l=5" % SCAN,
    "/api/v1/vulnerabilities?q=scan_id:%s&l=5" % SCAN,
    "/api/v1/scans/%s/vulnerabilities" % SCAN,
    "/api/v1/vulnerabilities?l=5",
]

for path in PATHS:
    try:
        code, data = ax.ax_api(path)
        rows = (data or {}).get("vulnerabilities") or []
        total = None
        if isinstance(data, dict):
            total = (data.get("pagination") or {}).get("total_count")
        print("%s -> http %s rows=%d total=%s" % (path, code, len(rows), total))
        for row in rows[:2]:
            print("   ", row.get("vt_name"), "|", row.get("affects_url"), "|", row.get("severity"))
    except Exception as exc:
        print("%s -> %s" % (path, str(exc)[:150]))
