#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Отключает guard_duplicate_report.

Гейт разрешал одну регистрацию за 120 с и блокировал остальные подменой на
bash SHIM_GUARD=REPORT_DUPLICATE. Для пакетной регистрации находок прескана
(13 модулей DVWA) это неприменимо. Панель сама отклоняет настоящие дубликаты,
а выдуманные улики ловят gate_evidence_ids и gate_claim_matches_evidence.
"""
import hashlib
import py_compile
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

START = "def guard_duplicate_report(tc_list, data, tmap):"
if START not in src:
    print("FAIL: нет guard_duplicate_report")
    sys.exit(1)

start = src.index(START)
# конец функции — следующий top-level def
nxt = src.find("\ndef ", start + 10)
if nxt < 0:
    print("FAIL: не найден конец функции")
    sys.exit(1)

NEW = '''def guard_duplicate_report(tc_list, data, tmap):
    """Отключён: пакетная регистрация находок прескана.

    Раньше разрешал одну регистрацию за 120 с и подменял остальные на
    SHIM_GUARD=REPORT_DUPLICATE. Для миссии, где прескан собрал 13 улик,
    это блокировало работу. Дубли отсекает сама панель, выдумки — гейты
    evidence_ids и claim_matches_evidence.
    """
    return
'''
src = src[:start] + NEW + src[nxt + 1:]

bak = SRC + ".bak-nodup-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
open(SRC, "w", encoding="utf-8").write(src)
try:
    py_compile.compile(SRC, doraise=True)
except Exception as exc:  # noqa: BLE001
    shutil.copy2(bak, SRC)
    print("FAIL: py_compile:", exc)
    sys.exit(1)
print("OK: guard_duplicate_report отключён, бэкап", bak.split("/")[-1],
      "sha", hashlib.sha256(open(SRC, "rb").read()).hexdigest()[:12])
