#!/usr/bin/env python3
"""Обновляет блок гейтов 5/9/14 в уже пропатченном llm_shim.py.

Заменяет ровно один непрерывный участок: от строки `import sqlite3` блока
до `def strip_blocked_bash(...)`. Вызовы гейтов и форс-подстановки не
трогает — они ставятся install_gates_5914.py один раз.
"""
import hashlib
import py_compile
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
BLOCK = "/root/gates_5_9_14.py"

START = "import sqlite3\nimport subprocess\n\nSYNTAX_GATE"
DEF_ANCHOR = "def strip_blocked_bash(tool_calls, data):"

src = open(P, encoding="utf-8").read()
block = open(BLOCK, encoding="utf-8").read()

if src.count(START) != 1:
    print("START_COUNT", src.count(START))
    sys.exit(2)
if src.count(DEF_ANCHOR) != 1:
    print("DEF_COUNT", src.count(DEF_ANCHOR))
    sys.exit(3)
if "tool_calls = gate_impact_marker(tool_calls, data)" not in src:
    print("NOT_INSTALLED")
    sys.exit(4)

start = src.index(START)
end = src.index(DEF_ANCHOR)
new = src[:start] + block.rstrip("\n") + "\n\n\n" + src[end:]

stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-gates5914u-" + stamp
shutil.copy2(P, bak)
with open(P, "w", encoding="utf-8") as f:
    f.write(new)

py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s delta=%+d"
      % (bak, hashlib.sha256(new.encode()).hexdigest()[:12],
         len(new) - len(src)))
