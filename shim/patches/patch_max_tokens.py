#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч: жёсткий потолок max_tokens для ответов модели (env SHIM_MAX_TOKENS).

Причина: модель уходит в многостраничный монолог вместо вызова инструментов,
а служебные вызовы панели могут генерировать без остановки, занимая GPU.
Потолок заставляет модель завершать ход и переходить к действию.
"""
import hashlib
import py_compile
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

if "SHIM_MAX_TOKENS" in src:
    print("SKIP: патч уже применён")
    sys.exit(0)

ANCHOR = '''                if isinstance(data, dict):
                    if "reasoning_effort" not in data:
                        data["reasoning_effort"] = "none"'''
NEW = '''                if isinstance(data, dict):
                    if "reasoning_effort" not in data:
                        data["reasoning_effort"] = "none"
                    _cap = int(os.environ.get("SHIM_MAX_TOKENS", "0") or 0)
                    if _cap > 0:
                        try:
                            _cur = int(data.get("max_tokens") or _cap)
                        except Exception:
                            _cur = _cap
                        data["max_tokens"] = min(_cur, _cap)'''
if ANCHOR not in src:
    print("FAIL: не найден якорь разбора тела запроса")
    sys.exit(1)
src = src.replace(ANCHOR, NEW, 1)

bak = SRC + ".bak-maxtok-" + time.strftime("%Y%m%d-%H%M%S")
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
