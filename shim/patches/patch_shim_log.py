#!/usr/bin/env python3
"""Instrument the blocklist so we can tell whether the shim ever sees a task call.

Without this the only evidence was the panel's DB, which cannot distinguish
"model called task directly to the panel" from "shim converted it and something
else created sessions".
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"
OLD = '            note = ("tool \'" + str(name) + "\' is disabled; continue the plan with "'
NEW = '''            try:
                with open(TOOL_LOG, "a", encoding="utf-8") as _f:
                    _f.write("blocked_tool=%s\\n" % name)
            except Exception:
                pass
            note = ("tool '" + str(name) + "' is disabled; continue the plan with "'''

src = open(P, encoding="utf-8").read()
if "blocked_tool=" in src:
    print("already patched")
    raise SystemExit(0)
if OLD not in src:
    raise SystemExit("anchor missing")
src = src.replace(OLD, NEW, 1)
shutil.copy2(P, f"{P}.bak-log-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched ok")
