#!/usr/bin/env python3
"""Stop post-report loops even when the model keeps chaining bash.

Condition: a successful report result is followed by two or more tool results
in the same turn. One follow-up is tolerated (e.g. a triage attempt); after
that the tools are removed and the model must answer in prose.
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "after_tools" in src:
    print("already patched")
    sys.exit(0)

OLD = '''    reports = 0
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

NEW = '''    reports = 0
    success = False
    success_idx = -1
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
            success_idx = idx
    if not (success or reports >= 2):
        return 0
    if last_report_idx >= 0 and any(
            isinstance(m, dict) and m.get("role") == "user"
            for m in msgs[last_report_idx + 1:]):
        return 0
    after_tools = 0
    if success_idx >= 0:
        after_tools = sum(1 for m in msgs[success_idx + 1:]
                          if isinstance(m, dict) and m.get("role") == "tool")
    tail_is_report = (last_report_idx == len(msgs) - 1)
    if not (tail_is_report or reports >= 2 or after_tools >= 2):
        return 0
'''

if OLD not in src:
    print("guard block not found")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)
shutil.copy2(P, P + ".bak-aftersuccess5-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched8")
