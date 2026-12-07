#!/usr/bin/env python3
"""Ставит гейты этапов 5/9/14 в боевой llm_shim.py.

Этап 5  gate_bash_syntax   — битая команда и curl без адреса заменяются
                             маркером SHIM_GUARD, ход не тратится впустую.
Этап 9  force_report_tool  — финал без tool_calls при наличии улик 200 и
                             без единой находки превращается в вызов
                             NEED_REPORT (не более SHIM_FORCE_REPORT_MAX раз).
Этап 14 gate_impact_marker — заявка на RCE/SQLi/upload/LFI без маркера
                             воздействия в снятой улике не регистрируется.
"""
import hashlib
import py_compile
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
BLOCK = "/root/gates_5_9_14.py"

src = open(P, encoding="utf-8").read()
if "def force_report_call(" in src:
    print("ALREADY_PATCHED")
    sys.exit(0)

block = open(BLOCK, encoding="utf-8").read()

DEF_ANCHOR = "def strip_blocked_bash(tool_calls, data):"
CALL_ANCHOR = "    tool_calls = gate_claim_matches_evidence(tool_calls, data)\n"

# 1. Тело гейтов — перед агрегатором strip_blocked_bash.
if src.count(DEF_ANCHOR) != 1:
    print("DEF_ANCHOR_COUNT", src.count(DEF_ANCHOR))
    sys.exit(2)
src = src.replace(DEF_ANCHOR, block.rstrip("\n") + "\n\n\n" + DEF_ANCHOR, 1)

# 2. Вызовы гейтов в общем конвейере (SSE / NDJSON / JSON пути).
if src.count(CALL_ANCHOR) != 1:
    print("CALL_ANCHOR_COUNT", src.count(CALL_ANCHOR))
    sys.exit(3)
src = src.replace(
    CALL_ANCHOR,
    CALL_ANCHOR
    + "    tool_calls = gate_bash_syntax(tool_calls, data)\n"
    + "    tool_calls = gate_impact_marker(tool_calls, data)\n", 1)

# 3. Форс-регистрация: финальный ответ без tool_calls.
SSE_OLD = ('                                _tc = synth_tool_call('
           '"".join(self._buf), self._tmap)\n'
           '                                if _tc:\n')
SSE_NEW = ('                                _tc = synth_tool_call('
           '"".join(self._buf), self._tmap)\n'
           '                                if not _tc:\n'
           '                                    _tc = force_report_tool(data)\n'
           '                                if _tc:\n')

ND_OLD = ('                    elif isinstance(_m, dict) and obj.get("done") '
          'and not any_tc:\n'
          '                        _tc = synth_tool_call('
          '_m.get("content") or "", self._tmap)\n'
          '                        if _tc:\n')
ND_NEW = ('                    elif isinstance(_m, dict) and obj.get("done") '
          'and not any_tc:\n'
          '                        _tc = synth_tool_call('
          '_m.get("content") or "", self._tmap)\n'
          '                        if not _tc:\n'
          '                            _tc = force_report_tool(_req_data)\n'
          '                        if _tc:\n')

JS_OLD = ('            if isinstance(_m, dict) and not _m.get("tool_calls"):\n'
          '                _tc = synth_tool_call('
          '_m.get("content") or "", self._tmap)\n'
          '                if _tc:\n')
JS_NEW = ('            if isinstance(_m, dict) and not _m.get("tool_calls"):\n'
          '                _tc = synth_tool_call('
          '_m.get("content") or "", self._tmap)\n'
          '                if not _tc:\n'
          '                    _tc = force_report_tool(_req_data)\n'
          '                if _tc:\n')

for name, old, new in (("SSE", SSE_OLD, SSE_NEW),
                       ("NDJSON", ND_OLD, ND_NEW),
                       ("JSON", JS_OLD, JS_NEW)):
    if src.count(old) != 1:
        print("%s_ANCHOR_COUNT" % name, src.count(old))
        sys.exit(4)
    src = src.replace(old, new, 1)

stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-gates5914-" + stamp
shutil.copy2(P, bak)

with open(P, "w", encoding="utf-8") as f:
    f.write(src)

py_compile.compile(P, doraise=True)
print("OK backup=%s sha=%s size=%d"
      % (bak, hashlib.sha256(src.encode()).hexdigest()[:12], len(src)))
print("checks gates=%d force=%d"
      % (src.count("gate_impact_marker(tool_calls"),
         src.count("force_report_tool(")))
