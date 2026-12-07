#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч шима: _generic_scan ищет маркер [[GENERIC-SCAN]] во всей истории.

Было: проверялось только последнее user-сообщение. После первого шага модели
последним user-сообщением становится tool-результат, маркер теряется, и строгий
набор инструментов отключается — модель уходит в task/подмиссии.
Стало: маркер ищется в любом user/system-сообщении.
"""
import os
import py_compile
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

OLD = '''def _generic_scan(msgs):
    """Последнее сообщение пользователя несёт маркер режима «только сайт»."""
    for m in reversed(msgs or []):
        if isinstance(m, dict) and m.get("role") == "user":
            c = m.get("content")
            text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
            return GENERIC_MARKER in (text or "")
    return False'''

NEW = '''def _generic_scan(msgs):
    """Маркер режима «только сайт» ищется во всей истории.

    Раньше смотрели только последнее user-сообщение. После первого шага модели
    последним user-сообщением становится tool-результат, маркер терялся и
    строгий набор инструментов отключался — модель уходила в task/подмиссии.
    """
    for m in msgs or []:
        if not isinstance(m, dict):
            continue
        if m.get("role") not in ("user", "system"):
            continue
        c = m.get("content")
        text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
        if GENERIC_MARKER in (text or ""):
            return True
    return False'''

if NEW in src:
    print("SKIP: патч уже применён")
    sys.exit(0)
if OLD not in src:
    print("FAIL: не найдена исходная _generic_scan")
    sys.exit(1)

src = src.replace(OLD, NEW, 1)
bak = SRC + ".bak-genhist-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
open(SRC, "w", encoding="utf-8").write(src)
try:
    py_compile.compile(SRC, doraise=True)
except Exception as exc:  # noqa: BLE001
    shutil.copy2(bak, SRC)
    print("FAIL: py_compile:", exc)
    sys.exit(1)
print("OK: патч применён, бэкап", os.path.basename(bak))
