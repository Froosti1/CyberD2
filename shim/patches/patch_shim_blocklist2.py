#!/usr/bin/env python3
"""Extend the unconditional blocklist: task, skill, add_intel, update_vrt_check.

Evidence: after blocking task, v10 substituted add_intel (4 calls) and
update_vrt_check (2 calls) — panel telemetry tools that add nothing to a mission
and dilute the plan. They are always disabled in this deployment, so the block
does not depend on the tools array.
"""
import shutil
import time

P = "/opt/llm-shim/llm_shim.py"
OLD = '        if name in ("task", "skill"):'
NEW = '        if name in ("task", "skill", "add_intel", "update_vrt_check", "web_get_session_context"):'

src = open(P, encoding="utf-8").read()
if "add_intel" in src:
    print("already patched")
    raise SystemExit(0)
if OLD not in src:
    raise SystemExit("anchor missing")

src = src.replace(OLD, NEW, 1)
shutil.copy2(P, f"{P}.bak-blocklist2-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").write(src)

import py_compile

py_compile.compile(P, doraise=True)
print("patched ok")
