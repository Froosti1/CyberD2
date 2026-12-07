#!/usr/bin/env python3
"""The Acunetix API silently ignores scan_id and target_id on /vulnerabilities.

Both queries returned the same instance-wide list, so a scan on one target pulled
another target's findings into the engagement folder. Filter client-side by the
scan's target_id, in both import and vulns.
"""
import os
import shutil
import time

PATH = "/opt/axmcp/server.py"
src = open(PATH, encoding="utf-8").read()
changed = []

# --- tool_vulns: resolve the scan's target and filter the list ---
anchor_v = '''    code, data = ax_api("/api/v1/vulnerabilities?%s" % urllib.parse.urlencode(params))
    vulns = data.get("vulnerabilities") or []
    counts = {}'''
repl_v = '''    code, data = ax_api("/api/v1/vulnerabilities?%s" % urllib.parse.urlencode(params))
    vulns = data.get("vulnerabilities") or []
    # this API ignores scan_id/target_id server-side, so filter here
    if scan_id and not target_id:
        try:
            _, _scan = ax_api("/api/v1/scans/%s" % scan_id)
            target_id = _scan.get("target_id")
        except Exception:
            target_id = None
    if target_id:
        vulns = [v for v in vulns if v.get("target_id") == target_id]
    counts = {}'''

if repl_v in src:
    print("tool_vulns filter already present")
elif anchor_v in src:
    src = src.replace(anchor_v, repl_v, 1)
    changed.append("tool_vulns")
else:
    print("WARN: tool_vulns anchor missing")

# --- tool_import: same filter before writing the artefacts ---
anchor_i = '''        if not cursor or not batch:
            break
    json_path = os.path.join(outdir, "findings-%s.json" % slug(scan_id))'''
repl_i = '''        if not cursor or not batch:
            break
    code, scan_info = ax_api("/api/v1/scans/%s" % scan_id)
    scan_target = (scan_info or {}).get("target_id")
    if scan_target:
        vulns = [v for v in vulns if v.get("target_id") == scan_target]
    json_path = os.path.join(outdir, "findings-%s.json" % slug(scan_id))'''

if "scan_target = (scan_info or {})" in src:
    print("tool_import filter already present")
elif anchor_i in src:
    src = src.replace(anchor_i, repl_i, 1)
    changed.append("tool_import")
else:
    print("WARN: tool_import anchor missing")

if changed:
    backup = PATH + ".%d.bak" % int(time.time())
    shutil.copy2(PATH, backup)
    open(PATH, "w", encoding="utf-8").write(src)
    print("patched: %s  backup: %s" % (", ".join(changed), backup))
print("size now: %d bytes" % os.path.getsize(PATH))
