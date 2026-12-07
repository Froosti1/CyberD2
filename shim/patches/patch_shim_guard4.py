#!/usr/bin/env python3
"""Global cooldown: at most one report_vulnerability per 120 s on this stand.

Conversation fingerprints proved unstable (system prompt changes per request),
and the panel's tool-result shape is not always plain text, so both keys missed.
A process-wide timestamp is coarse but deterministic: one mission at a time on
this box, and a second distinct finding is a separate, deliberate run.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

NEW = r'''
_LAST_REG = [0.0]


def guard_duplicate_report(tc_list, data, tmap):
    """Allow one registration per cooldown window across the process."""
    if not tc_list:
        return
    if "bash" not in (tmap or {}):
        return

    text = _ctx_text(data)
    already = ("Recorded as VULN-" in text) or ("status: draft" in text)
    now = time.time()
    cooling = (now - _LAST_REG[0]) < 120

    for tc in tc_list:
        fn = (tc or {}).get("function") or {}
        if fn.get("name") != "report_vulnerability":
            continue
        if already or cooling:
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
            _LAST_REG[0] = now

'''

src = open(P, encoding="utf-8").read()
start = src.find("def guard_duplicate_report(tc_list, data, tmap):")
end = src.find("def note_fence(cmd):")
if start < 0 or end < 0 or end < start:
    raise SystemExit("guard function not found")

src = src[:start] + NEW.lstrip("\n") + "\n" + src[end:]
shutil.copy2(P, f"{P}.bak-guard4-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile
py_compile.compile(P, doraise=True)
print("patched ok")
