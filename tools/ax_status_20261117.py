#!/usr/bin/env python3
"""Query Acunetix scan list through the MCP helper's configured API client."""
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

try:
    data = ax.ax_api("/api/v1/scans?l=20")
except Exception as exc:
    print("AX_ERROR:", str(exc)[:300])
    raise SystemExit(1)

if isinstance(data, tuple):
    data = next((item for item in reversed(data) if isinstance(item, dict)), {})
scans = (data or {}).get("scans") or []
print("status=%s" % (data.get("status") if isinstance(data, dict) else None))
print("count=%d" % len(scans))
for sc in scans:
    cs = sc.get("current_session") or {}
    print("%s | %s | %s | %s | %s" % (
        sc.get("scan_id"),
        (sc.get("target") or {}).get("address"),
        cs.get("status"),
        cs.get("start_date"),
        cs.get("severity_counts") if cs.get("severity_counts") else "",
    ))
