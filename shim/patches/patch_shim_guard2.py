#!/usr/bin/env python3
"""Extend the duplicate guard to parallel tool calls in one assistant message.

v7 emitted eight report_vulnerability calls in a single message; none had a
result yet, so the "already recorded" check passed for all of them and the panel
wrote eight copies. New rule: within one batch keep the first report call only,
unless a registration result already exists — then block all.
"""
import json
import re
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

NEW_FUNC = r'''
def guard_duplicate_report(tc_list, data, tmap):
    """Allow at most one report_vulnerability per batch and per session."""
    if not tc_list:
        return
    text = _ctx_text(data)
    already = ("Recorded as VULN-" in text) or ("status: draft" in text)
    if "bash" not in (tmap or {}):
        return

    kept = False
    for tc in tc_list:
        fn = (tc or {}).get("function") or {}
        if fn.get("name") != "report_vulnerability":
            continue
        if already or kept:
            fn["name"] = "bash"
            fn["arguments"] = json.dumps({
                "command": "echo 'находка уже зарегистрирована; повторная запись отменена' >&2; exit 1",
                "description": "duplicate registration blocked"}, ensure_ascii=False)
            if TOOL_LOG:
                try:
                    with open(TOOL_LOG, "a", encoding="utf-8") as f:
                        f.write("duplicate_report_blocked\n")
                except Exception:
                    pass
        else:
            kept = True

'''

src = open(P, encoding="utf-8").read()
start = src.find("def guard_duplicate_report(tc_list, data, tmap):")
end = src.find("def note_fence(cmd):")
if start < 0 or end < 0 or end < start:
    raise SystemExit("guard function not found")

src = src[:start] + NEW_FUNC.lstrip("\n") + "\n" + src[end:]
shutil.copy2(P, f"{P}.bak-guard2-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile
py_compile.compile(P, doraise=True)
print("patched ok")
