#!/usr/bin/env python3
"""Cut tools out of the request once a finding is registered.

The panel loops on report_vulnerability / task after a successful
registration. Delta-level rewriting does not survive the panel's
accumulator, but the request body does: if the transcript already
contains a successful report tool result (or two report attempts),
drop the tools array and demand the final report.
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "strip_tools_after_success" in src:
    print("already patched")
    sys.exit(0)

FUNC = '''
_STRIP_NOTE = (
    "\\u0421\\u0422\\u041e\\u041f: \\u043d\\u0430\\u0445\\u043e\\u0434\\u043a\\u0430 \\u0443\\u0436\\u0435 "
    "\\u0437\\u0430\\u0440\\u0435\\u0433\\u0438\\u0441\\u0442\\u0440\\u0438\\u0440\\u043e\\u0432\\u0430\\u043d\\u0430. "
    "\\u0418\\u043d\\u0441\\u0442\\u0440\\u0443\\u043c\\u0435\\u043d\\u0442\\u044b \\u043e\\u0442\\u043a\\u043b\\u044e\\u0447\\u0435\\u043d\\u044b. "
    "\\u041d\\u0435 \\u0432\\u044b\\u0437\\u044b\\u0432\\u0430\\u0439 \\u043d\\u0438 \\u043e\\u0434\\u0438\\u043d \\u0438\\u043d\\u0441\\u0442\\u0440\\u0443\\u043c\\u0435\\u043d\\u0442. "
    "\\u041d\\u0430\\u043f\\u0438\\u0448\\u0438 \\u0444\\u0438\\u043d\\u0430\\u043b\\u044c\\u043d\\u044b\\u0439 \\u043e\\u0442\\u0447\\u0451\\u0442: "
    "\\u0447\\u0442\\u043e \\u043d\\u0430\\u0439\\u0434\\u0435\\u043d\\u043e, \\u0433\\u0434\\u0435, "
    "\\u043a\\u0430\\u043a \\u0432\\u043e\\u0441\\u043f\\u0440\\u043e\\u0438\\u0437\\u0432\\u0435\\u0441\\u0442\\u0438, "
    "\\u043a\\u0440\\u0438\\u0442\\u0438\\u0447\\u043d\\u043e\\u0441\\u0442\\u044c."
)
_BAD_HINTS = ("error", "denied", "duplicate", "already", "reject", "fail", "invalid", "scope", "forbidden")


def _is_report_tool(name):
    n = (name or "").lower()
    return "vuln" in n and ("report" in n or "create" in n or "add" in n)


def _tool_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
            elif isinstance(part, str):
                parts.append(part)
        return " ".join(parts)
    return ""


def strip_tools_after_success(data):
    msgs = data.get("messages")
    if not isinstance(msgs, list):
        return 0
    names = {}
    for m in msgs:
        if not isinstance(m, dict):
            continue
        for tc in (m.get("tool_calls") or []):
            if isinstance(tc, dict):
                cid = tc.get("id")
                fn = tc.get("function") or {}
                if cid and isinstance(fn.get("name"), str):
                    names[cid] = fn["name"]
    reports = 0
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
    data.pop("tools", None)
    data.pop("tool_choice", None)
    data.pop("parallel_tool_calls", None)
    if not any(isinstance(m, dict) and m.get("content") == _STRIP_NOTE for m in msgs):
        msgs.append({"role": "system", "content": _STRIP_NOTE})
    try:
        with open("/var/log/llm-tools.log", "a", encoding="utf-8") as f:
            f.write("AFTER_SUCCESS_STRIP success=%s reports=%d tools=%d\\n"
                    % (success, reports, len(msgs)))
    except Exception:
        pass
    return 1
'''

MARK = "class Handler(http.server.BaseHTTPRequestHandler):"
if MARK not in src:
    print("marker missing")
    sys.exit(1)
src = src.replace(MARK, FUNC + "\n\n" + MARK, 1)

OLD = "                    prime_fuse_from_transcript(data)\n"
NEW = ("                    prime_fuse_from_transcript(data)\n"
       "                    strip_tools_after_success(data)\n")
if OLD not in src:
    print("call site missing")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)

shutil.copy2(P, P + ".bak-aftersuccess-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched")
