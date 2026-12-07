#!/usr/bin/env python3
"""Вставляет gate_fresh_args в llm_shim.py перед strip_blocked_bash."""
import hashlib
import py_compile
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
BLOCK = "/root/fresh_args_block.py"

src = open(P, encoding="utf-8").read()
if "def gate_fresh_args(" in src:
    print("ALREADY_PATCHED")
    sys.exit(0)

block = open(BLOCK, encoding="utf-8").read()
anchor = "def strip_blocked_bash(tool_calls, data):"
call_anchor = "    tool_calls = gate_claim_matches_evidence(tool_calls, data)\n"

if src.count(anchor) != 1:
    print("ANCHOR_COUNT", src.count(anchor))
    sys.exit(2)
if src.count(call_anchor) != 1:
    print("CALL_ANCHOR_COUNT", src.count(call_anchor))
    sys.exit(3)

src = src.replace(anchor, block + anchor, 1)
src = src.replace(
    call_anchor,
    call_anchor + "    tool_calls = gate_fresh_args(tool_calls, data)\n", 1)

stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-freshargs-" + stamp
shutil.copy2(P, bak)

with open(P, "w", encoding="utf-8") as f:
    f.write(src)

py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s size=%d"
      % (bak, hashlib.sha256(src.encode()).hexdigest()[:12], len(src)))
