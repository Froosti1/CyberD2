#!/usr/bin/env python3
"""Stop text-mode XML calls for tools that are not offered anyway.

The panel parses <tool_call>name<arg_key>..</arg_key>..</tool_call> out of
assistant text, so a model can still spawn `task` subagents even though the
tool is absent from the request. A stop sequence truncates that prose before
the block completes; structured calls are unaffected.
"""
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "BLOCKED_TEXT_CALL_STOPS" in src:
    print("already patched")
    sys.exit(0)

FUNC = '''
BLOCKED_TEXT_CALL_STOPS = (
    "<tool_call>task", "<tool_call>skill", "<tool_call>add_intel",
    "<tool_call>triage", "<tool_call>update_vrt", "<tool_call>web_get_session",
    "<tool_call>todowrite", "<tool_call>question", "<tool_call>enrich",
)


def block_text_calls(data):
    """Truncate generation when the model starts a blocked tool in prose."""
    stops = data.get("stop")
    if isinstance(stops, str):
        stops = [stops]
    if not isinstance(stops, list):
        stops = []
    added = 0
    for s in BLOCKED_TEXT_CALL_STOPS:
        if s not in stops:
            stops.append(s)
            added += 1
    if added:
        data["stop"] = stops
    return added
'''

MARK = "def prune_tools(data):"
if MARK not in src:
    print("marker missing")
    sys.exit(1)
src = src.replace(MARK, FUNC + "\n\n" + MARK, 1)

OLD = "                    tb, ta, tnames = prune_tools(data)\n"
NEW = ("                    tb, ta, tnames = prune_tools(data)\n"
       "                    block_text_calls(data)\n")
if OLD not in src:
    print("call site missing")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)

shutil.copy2(P, P + ".bak-aftersuccess4-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched4")
