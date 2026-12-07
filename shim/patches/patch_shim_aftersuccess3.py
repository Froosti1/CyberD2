#!/usr/bin/env python3
"""When tools are stripped, cut generation at a text-mode tool_call block.

The panel also parses <tool_call> XML out of assistant text, so a model that
keeps calling tools in prose can bypass the missing tools array. A stop
sequence truncates that prose before the block is complete.
"""
import json
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "STRIP_STOP" in src:
    print("already patched")
    sys.exit(0)

OLD = '''    data.pop("tools", None)
    data.pop("tool_choice", None)
    data.pop("parallel_tool_calls", None)
'''
NEW = '''    data.pop("tools", None)
    data.pop("tool_choice", None)
    data.pop("parallel_tool_calls", None)
    _stops = data.get("stop")
    if isinstance(_stops, str):
        _stops = [_stops]
    if not isinstance(_stops, list):
        _stops = []
    for _s in ("<tool_call>", "</tool_call>", "<arg_key>"):
        if _s not in _stops:
            _stops.append(_s)
    data["stop"] = _stops
    STRIP_STOP = True
'''

if OLD not in src:
    print("target block not found")
    sys.exit(1)
src = src.replace(OLD, NEW, 1)
shutil.copy2(P, P + ".bak-aftersuccess3-" + time.strftime("%H%M%S"))
open(P, "w", encoding="utf-8").write(src)
print("patched3", len(src))
