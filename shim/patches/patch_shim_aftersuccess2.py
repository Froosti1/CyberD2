#!/usr/bin/env python3
"""Refine the after-success guard: never block a new mission.

If a fresh user message follows the report tool result, the session has moved
on to a new task and the tools must stay available.
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "last_report_idx" in src:
    print("already patched")
    sys.exit(0)

OLD = '''    reports = 0
    success = False
    for m in msgs:
        if not isinstance(m, dict) or m.get("role") != "tool":
            continue
        if not _is_report_tool(names.get(m.get("tool_call_id"))):
            continue
        reports += 1
        txt = _tool_text(m.get("content")).lower()
        if txt and not any(b in txt for b in _BAD_HINTS):
            success = True
    if not (success or reports >= 2):
        return 0
'''

NEW = '''    reports = 0
    success = False
    last_report_idx = -1
    for idx, m in enumerate(msgs):
        if not isinstance(m, dict) or m.get("role") != "tool":
            continue
        if not _is_report_tool(names.get(m.get("tool_call_id"))):
            continue
        reports += 1
        last_report_idx = idx
        txt = _tool_text(m.get("content")).lower()
        if txt and not any(b in txt for b in _BAD_HINTS):
            success = True
    if not (success or reports >= 2):
        return 0
    if last_report_idx >= 0 and any(
            isinstance(m, dict) and m.get("role") == "user"
            for m in msgs[last_report_idx + 1:]):
        return 0
'''

if OLD not in src:
    print("target block not found")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)
shutil.copy2(P, P + ".bak-aftersuccess2-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched2")
