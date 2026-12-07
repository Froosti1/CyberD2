#!/usr/bin/env python3
"""Обновляет блок гейтов 5/9/14 + форму отчёта в боевом llm_shim.py.

Отличия от update_gates_5914.py:
  * заменяет тот же непрерывный участок тела гейтов;
  * добавляет вызов gate_report_shape в общий конвейер, если его там нет.
Вызовы остальных гейтов и форс-подстановки не трогает.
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
BASH_CALL = "    tool_calls = gate_bash_syntax(tool_calls, data)\n"
SHAPE_CALL = "    tool_calls = gate_report_shape(tool_calls, data)\n"
FINISH_CALL = "    tool_calls = gate_cover_finish(tool_calls, data)\n"
EVID_CALL = "    tool_calls = gate_evidence_ids(tool_calls, data)\n"
FILL_CALL = "    tool_calls = gate_evidence_fill(tool_calls, data)\n"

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

if new.count(BASH_CALL) != 1:
    print("BASH_CALL_COUNT", new.count(BASH_CALL))
    sys.exit(5)
if SHAPE_CALL not in new:
    new = new.replace(BASH_CALL, BASH_CALL + SHAPE_CALL, 1)
if FINISH_CALL not in new:
    new = new.replace(SHAPE_CALL, SHAPE_CALL + FINISH_CALL, 1)
# Авто-подстановка улик должна идти ДО запрета пустых id.
if FILL_CALL not in new and EVID_CALL in new:
    new = new.replace(EVID_CALL, FILL_CALL + EVID_CALL, 1)

stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-gates5914v2-" + stamp
shutil.copy2(P, bak)
with open(P, "w", encoding="utf-8") as f:
    f.write(new)

py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s delta=%+d shape=%d"
      % (bak, hashlib.sha256(new.encode()).hexdigest()[:12],
         len(new) - len(src), new.count(SHAPE_CALL)))
