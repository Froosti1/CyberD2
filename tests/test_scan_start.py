#!/usr/bin/env python3
"""Verify that acunetix_scan_start resolves a scan_id and the scan really runs."""
import re
import sys
import time

sys.path.insert(0, "/opt/axmcp")
import server  # noqa: E402


def main():
    out = server.tool_scan_start({"url": "http://testaspnet.vulnweb.com/"})
    text = out.get("text", "")
    print(text)
    m = re.search(r"scan_id:\s*([0-9a-f-]{36})", text)
    if not m:
        print("NO_SCAN_ID")
        return 1
    scan_id = m.group(1)
    for i in range(4):
        time.sleep(15)
        st = server.tool_scan_status({"scan_id": scan_id}).get("text", "")
        line = [l for l in st.splitlines() if l.startswith("status") or l.startswith("threat")]
        print("t+%ds %s" % ((i + 1) * 15, " | ".join(line)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
