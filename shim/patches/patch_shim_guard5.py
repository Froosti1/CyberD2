#!/usr/bin/env python3
"""Guard must not depend on the tools array.

The panel omits `tools` on follow-up requests, so tmap was empty and the guard
returned early — that is why duplicates kept appearing. Block by time window
regardless of whether the request advertises tools.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"

src = open(P, encoding="utf-8").read()
gate = '    if "bash" not in (tmap or {}):\n        return\n'
if gate not in src:
    raise SystemExit("gate not found")
src = src.replace(gate, "    # no tools-array gate: block even when the panel omits tools\n", 1)

shutil.copy2(P, f"{P}.bak-guard5-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile
py_compile.compile(P, doraise=True)
print("patched ok")
