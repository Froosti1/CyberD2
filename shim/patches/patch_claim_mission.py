#!/usr/bin/env python3
"""Включает gate_claim_matches_evidence для миссий, а не только generic-scan.

Найдено на прогоне v47: модель зарегистрировала «exec (high)», хотя в
уликах были /vulnerabilities/brute и два 404 /vulnerabilities/upload.
Гейт не сработал, потому что был привязан к режиму [[GENERIC-SCAN]].
"""
import hashlib
import py_compile
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
src = open(P, encoding="utf-8").read()

if "and not _is_mission(msgs)" in src:
    print("ALREADY_PATCHED")
    sys.exit(0)

OLD = """    if not _generic_scan((data or {}).get("messages") or []):
        return tool_calls
"""
NEW = """    _msgs = (data or {}).get("messages") or []
    if not _generic_scan(_msgs) and not _is_mission(_msgs):
        return tool_calls
"""

n = src.count(OLD)
if n != 1:
    print("ANCHOR_COUNT", n)
    sys.exit(2)

src = src.replace(OLD, NEW, 1)
stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-claimmission-" + stamp
shutil.copy2(P, bak)
with open(P, "w", encoding="utf-8") as f:
    f.write(src)
py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s" % (bak, hashlib.sha256(src.encode()).hexdigest()[:12]))
