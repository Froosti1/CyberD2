#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч: настраиваемый лимит регистраций находок за миссию.

Сейчас действует жёсткий предохранитель: после первого успешного
report_vulnerability prime_fuse_from_transcript взводит fuse на каждом
следующем запросе, поэтому миссия не может зарегистрировать больше одной
находки. Для замера качества детекции на DVWA high (до 11 находок) это
делает измерение бессмысленным.

Вводим env SHIM_REPORT_LIMIT (по умолчанию 1 — прежнее поведение):
  - fuse хранит счётчик регистраций в пределах запроса;
  - _fuse_used() сравнивает счётчик с лимитом;
  - prime_fuse_from_transcript не взводит fuse, если лимит > 1.
"""
import hashlib
import os
import py_compile
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

if "SHIM_REPORT_LIMIT" in src:
    print("SKIP: патч уже применён")
    sys.exit(0)

# 1. счётчик вместо флага
OLD_SET = '''def _fuse_used():
    return bool(getattr(_TL, "fuse", False))


def _fuse_set(value):
    _TL.fuse = bool(value)'''
NEW_SET = '''REPORT_LIMIT = max(1, int(os.environ.get("SHIM_REPORT_LIMIT", "1") or 1))


def _fuse_used():
    """Достигнут ли лимит регистраций в текущем запросе.

    По умолчанию лимит 1 — прежнее поведение. Для миссий, где прескан собрал
    несколько находок, лимит поднимается через SHIM_REPORT_LIMIT.
    """
    if REPORT_LIMIT <= 1:
        return bool(getattr(_TL, "fuse", False))
    return int(getattr(_TL, "fuse_count", 0)) >= REPORT_LIMIT


def _fuse_set(value):
    if value:
        _TL.fuse_count = int(getattr(_TL, "fuse_count", 0)) + 1
        _TL.fuse = True
    else:
        _TL.fuse = False
        _TL.fuse_count = 0'''
if OLD_SET not in src:
    print("FAIL: не найдены _fuse_used/_fuse_set")
    sys.exit(1)
src = src.replace(OLD_SET, NEW_SET, 1)

# 2. не праймить fuse, если лимит больше одного
OLD_PRIME = '''def prime_fuse_from_transcript(data):
    """Set the fuse when the conversation already contains a recorded finding."""
    try:'''
NEW_PRIME = '''def prime_fuse_from_transcript(data):
    """Set the fuse when the conversation already contains a recorded finding.

    При SHIM_REPORT_LIMIT > 1 не взводим: миссия должна иметь возможность
    зарегистрировать несколько подтверждённых находок.
    """
    if REPORT_LIMIT > 1:
        return
    try:'''
if OLD_PRIME not in src:
    print("FAIL: не найден prime_fuse_from_transcript")
    sys.exit(1)
src = src.replace(OLD_PRIME, NEW_PRIME, 1)

bak = SRC + ".bak-reportlimit-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
open(SRC, "w", encoding="utf-8").write(src)
try:
    py_compile.compile(SRC, doraise=True)
except Exception as exc:  # noqa: BLE001
    shutil.copy2(bak, SRC)
    print("FAIL: py_compile:", exc)
    sys.exit(1)
print("OK: патч применён, бэкап", os.path.basename(bak),
      "sha", hashlib.sha256(open(SRC, "rb").read()).hexdigest()[:12])
