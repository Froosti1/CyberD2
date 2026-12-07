#!/usr/bin/env python3
"""Abort the long-running wondertech scan via the Acunetix API."""
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

SCAN = "c3404c20-2a80-4929-8a86-ea37d14f2ba4"

for path, method, body in (
    ("/api/v1/scans/%s/abort" % SCAN, "POST", None),
    ("/api/v1/scans/%s" % SCAN, "PATCH", {"current_session": {"status": "aborted"}}),
):
    try:
        out = ax.ax_api(path, method, body=body)
        print("%s %s -> %s" % (method, path, str(out)[:200]))
        break
    except Exception as exc:
        print("%s %s FAILED: %s" % (method, path, str(exc)[:200]))

try:
    code, data = ax.ax_api("/api/v1/scans/%s" % SCAN)
    session = data.get("current_session") or {}
    print("STATUS: %s" % (session.get("status") or data.get("status")))
except Exception as exc:
    print("STATUS ERR:", str(exc)[:200])
