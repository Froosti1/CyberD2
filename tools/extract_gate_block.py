#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_gate_block.py — вырезает установленный блок гейтов из боевого шима.

Нужен, чтобы прогнать тесты именно против того кода, который работает на
сервере, а не против локальной копии.
"""
import hashlib
import sys

P = "/opt/llm-shim/llm_shim.py"
OUT = "/tmp/live_gate_block.py"
START = "import sqlite3\nimport subprocess\n\nSYNTAX_GATE"
END = "def strip_blocked_bash(tool_calls, data):"

src = open(P, encoding="utf-8").read()
if src.count(START) != 1 or src.count(END) != 1:
    print("ANCHORS start=%d end=%d" % (src.count(START), src.count(END)))
    sys.exit(2)
block = src[src.index(START):src.index(END)].rstrip("\n") + "\n"
open(OUT, "w", encoding="utf-8").write(block)
print("block=%s sha=%s lines=%d"
      % (OUT, hashlib.sha256(block.encode()).hexdigest()[:12],
         len(block.splitlines())))
