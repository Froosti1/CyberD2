#!/usr/bin/env python3
"""Persist the advertised tool map across requests.

Root cause of recurring `task` calls: the panel omits the tools array on
follow-up requests, so tmap was empty and every tmap-gated repair (blocking
non-advertised tools, filling bash defaults) silently disabled itself. Keep the
last non-empty map and use it as the fallback.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

HELPER = '''_LAST_TMAP = {}


def remember_tools(tmap):
    """Keep the last non-empty tool map for requests that omit `tools`."""
    if tmap:
        _LAST_TMAP.clear()
        _LAST_TMAP.update(tmap)


def effective_tmap(tmap):
    return tmap or _LAST_TMAP


'''

src = open(P, encoding="utf-8").read()

if "_LAST_TMAP" in src:
    print("already patched")
    raise SystemExit(0)

a1 = "def fill_tool_defaults(tc_list, tmap=None):"
if a1 not in src:
    raise SystemExit("anchor fill missing")
src = src.replace(a1, HELPER + a1, 1)

a2 = '''    for tc in tc_list or []:
        fn = (tc or {}).get("function") or {}
        name = fn.get("name")
        args = fn.get("arguments")
        d = None'''
if a2 not in src:
    raise SystemExit("anchor body missing")
src = src.replace(a2, '''    tmap = effective_tmap(tmap)
    for tc in tc_list or []:
        fn = (tc or {}).get("function") or {}
        name = fn.get("name")
        args = fn.get("arguments")
        d = None''', 1)

a3 = "                    self._tmap = tool_map(data)\n"
if a3 not in src:
    raise SystemExit("anchor assignment missing")
src = src.replace(a3, a3 + "                    remember_tools(self._tmap)\n", 1)

a4 = "        self._tmap = tool_map(body_obj) if isinstance(body_obj, dict) else {}\n"
if a4 in src:
    src = src.replace(a4, a4 + "        remember_tools(self._tmap)\n", 1)

shutil.copy2(P, f"{P}.bak-toolmap-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched:", src.count("_LAST_TMAP"))
