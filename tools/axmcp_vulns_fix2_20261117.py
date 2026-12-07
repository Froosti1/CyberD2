#!/usr/bin/env python3
"""Collect all findings before applying the display limit in acunetix_vulns."""
PATH = "/opt/axmcp/server.py"

OLD = '''    vulns = _collect_vulns(target_id, limit=max(100, int(args.get("limit") or 2000)))
'''
NEW = '''    vulns = _collect_vulns(target_id, limit=5000)
    if args.get("limit"):
        vulns = vulns[:max(1, int(args["limit"]))]
'''

src = open(PATH, encoding="utf-8").read()
if OLD not in src:
    raise SystemExit("pattern not found")
open(PATH, "w", encoding="utf-8").write(src.replace(OLD, NEW, 1))
print("patched")
