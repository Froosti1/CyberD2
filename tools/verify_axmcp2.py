#!/usr/bin/env python3
"""Exercise the patched Acunetix MCP tools directly (no MCP transport)."""
import sys
import time

sys.path.insert(0, "/opt/axmcp")
import server  # noqa: E402

SCAN = "b28664d6-9502-458d-9332-b13b5745c18f"


def show(name, fn, args):
    started = time.time()
    try:
        out = fn(args)
        text = out.get("text", "") if isinstance(out, dict) else str(out)
        print("\n=== %s (%.1fs) ===" % (name, time.time() - started))
        print(text[:1400])
        return True
    except Exception as exc:
        print("\n=== %s FAILED (%.1fs) ===" % (name, time.time() - started))
        print("%r" % (exc,))
        return False


def main():
    ok = True
    ok &= show("acunetix_status", server.tool_status, {})
    ok &= show("acunetix_targets", server.tool_targets, {})
    ok &= show("acunetix_scan_status", server.tool_scan_status, {"scan_id": SCAN})
    ok &= show("acunetix_vulns", server.tool_vulns, {"scan_id": SCAN, "limit": 8})
    ok &= show("acunetix_report", server.tool_report,
               {"scan_id": SCAN, "format": "pdf", "host": "testaspnet.vulnweb.com",
                "timeout": 300})
    print("\nRESULT:", "ALL_OK" if ok else "FAILURES")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
