#!/usr/bin/env python3
"""Session-level cooldown for report_vulnerability.

Ollama streams parallel tool calls as separate chunks, so a per-batch check
cannot see siblings. Key the guard on the conversation fingerprint (system prompt
+ first user message) and block any further registration in that conversation
for a cooldown window, regardless of how the calls are chunked.
"""
import re
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

NEW = r'''
_REG_RECENT = {}


def _conv_fp(data):
    msgs = (data or {}).get("messages") or []
    if not msgs:
        return "empty"
    first = msgs[0].get("content") if isinstance(msgs[0], dict) else ""
    sys_txt = first if isinstance(first, str) else ""
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "user":
            sys_txt += "|" + str(m.get("content") or "")[:400]
            break
    return str(hash(sys_txt[:1200]))


def guard_duplicate_report(tc_list, data, tmap):
    """Allow one registration per conversation per cooldown window."""
    if not tc_list:
        return
    if "bash" not in (tmap or {}):
        return

    text = _ctx_text(data)
    already = ("Recorded as VULN-" in text) or ("status: draft" in text)
    fp = _conv_fp(data)
    now = time.time()
    cooling = (now - _REG_RECENT.get(fp, 0)) < 180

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
            _REG_RECENT[fp] = now

'''

src = open(P, encoding="utf-8").read()
start = src.find("def guard_duplicate_report(tc_list, data, tmap):")
end = src.find("def note_fence(cmd):")
if start < 0 or end < 0 or end < start:
    raise SystemExit("guard function not found")

src = src[:start] + NEW.lstrip("\n") + "\n" + src[end:]
shutil.copy2(P, f"{P}.bak-guard3-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile
py_compile.compile(P, doraise=True)
print("patched ok")
