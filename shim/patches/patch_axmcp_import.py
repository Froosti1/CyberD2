#!/usr/bin/env python3
"""Fix axmcp: acunetix_import asked for l=500, which the API rejects above 100.

Adds cursor pagination so the import returns every finding, and clamps an
explicit limit in tool_vulns to the same ceiling. Backs the file up first.
"""
import os
import shutil
import time

PATH = "/opt/axmcp/server.py"
old_import = '''    params = {"scan_id": scan_id, "l": "500"}
    code, data = ax_api("/api/v1/vulnerabilities?%s" % urllib.parse.urlencode(params))
    vulns = data.get("vulnerabilities") or []'''
new_import = '''    vulns, cursor = [], None
    while True:
        params = {"scan_id": scan_id, "l": "100"}
        if cursor:
            params["c"] = cursor
        code, data = ax_api("/api/v1/vulnerabilities?%s" % urllib.parse.urlencode(params))
        batch = data.get("vulnerabilities") or []
        vulns.extend(batch)
        page = data.get("pagination") or {}
        cursor = data.get("next_cursor") or page.get("next_cursor")
        if not cursor or not batch:
            break'''

old_limit = '    params = {"l": str(int(args.get("limit") or 100))}'
new_limit = '    params = {"l": str(min(100, max(1, int(args.get("limit") or 100))))}'

src = open(PATH, encoding="utf-8").read()
if new_import.split("\n")[0].strip() in src and "cursor" in src.split("def tool_import")[1][:400]:
    print("import pagination already patched")
else:
    if old_import not in src:
        raise SystemExit("anchor for tool_import not found - refusing to guess")
    backup = PATH + ".%d.bak" % int(time.time())
    shutil.copy2(PATH, backup)
    src = src.replace(old_import, new_import, 1)
    print("tool_import patched, backup: %s" % backup)

if new_limit in src:
    print("tool_vulns limit already clamped")
elif old_limit in src:
    src = src.replace(old_limit, new_limit, 1)
    print("tool_vulns limit clamped to 100")
else:
    print("tool_vulns anchor missing, skipped")

open(PATH, "w", encoding="utf-8").write(src)
print("size now: %d bytes" % os.path.getsize(PATH))
