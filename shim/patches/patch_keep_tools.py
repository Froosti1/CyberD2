#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч: strip_tools_after_success не срабатывает в режиме [[GENERIC-SCAN]].

После первой успешной регистрации хук убирал инструменты, и модель не могла
зарегистрировать остальные находки прескана — вместо этого писала текст
«все 13 зарегистрированы», что не соответствовало базе.
"""
import hashlib
import py_compile
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

OLD = '''def strip_tools_after_success(data):
    msgs = data.get("messages")'''
NEW = '''def strip_tools_after_success(data):
    # В режиме «только сайт» модель регистрирует весь список находок прескана,
    # поэтому инструменты после первого успеха не убираем.
    if _generic_scan((data or {}).get("messages") or []):
        return 0
    msgs = data.get("messages")'''

if NEW in src:
    print("SKIP: патч уже применён")
    sys.exit(0)
if OLD not in src:
    print("FAIL: не найден strip_tools_after_success")
    sys.exit(1)

src = src.replace(OLD, NEW, 1)
bak = SRC + ".bak-keeptools-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
open(SRC, "w", encoding="utf-8").write(src)
try:
    py_compile.compile(SRC, doraise=True)
except Exception as exc:  # noqa: BLE001
    shutil.copy2(bak, SRC)
    print("FAIL: py_compile:", exc)
    sys.exit(1)
print("OK: патч применён, бэкап", bak.split("/")[-1],
      "sha", hashlib.sha256(open(SRC, "rb").read()).hexdigest()[:12])
