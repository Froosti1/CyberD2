#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч шима для пакетной регистрации находок в режиме [[GENERIC-SCAN]].

1. guard_duplicate_report блокировал все регистрации, кроме одной за 120 с.
   Для DVWA нужно 13 находок — в generic-режиме снимаем ограничение.
2. Добавляем диагностику: если маркер режима не найден, пишем в
   /var/log/generic-debug.log роли сообщений и наличие ключевых строк.
"""
import os
import py_compile
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
src = open(SRC, encoding="utf-8").read()

# ---------- 1. снять блокировку повторных регистраций ----------
OLD = '''def guard_duplicate_report(tc_list, data, tmap):
    """Allow one registration per cooldown window across the process."""
    if not tc_list:
        return
    # no tools-array gate: block even when the panel omits tools
'''
NEW = '''def guard_duplicate_report(tc_list, data, tmap):
    """Allow one registration per cooldown window across the process.

    В режиме [[GENERIC-SCAN]] ограничение снято: прескан уже собрал все улики,
    и модель должна зарегистрировать весь список находок за одну миссию.
    """
    if not tc_list:
        return
    if _generic_scan((data or {}).get("messages") or []) or \\
            GENERIC_MARKER in _ctx_text(data):
        return
    # no tools-array gate: block even when the panel omits tools
'''
if OLD in src:
    src = src.replace(OLD, NEW, 1)
elif "В режиме [[GENERIC-SCAN]] ограничение снято" not in src:
    print("FAIL: не найден guard_duplicate_report")
    sys.exit(1)

# ---------- 2. диагностика режима ----------
OLD2 = '''    for m in msgs or []:
        if not isinstance(m, dict):
            continue
        if m.get("role") not in ("user", "system"):
            continue
        c = m.get("content")
        text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
        if GENERIC_MARKER in (text or ""):
            return True
    return False'''
NEW2 = '''    found = False
    for m in msgs or []:
        if not isinstance(m, dict):
            continue
        if m.get("role") not in ("user", "system"):
            continue
        c = m.get("content")
        text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
        if GENERIC_MARKER in (text or ""):
            found = True
            break
    if not found:
        try:
            now = time.time()
            if now - _GENERIC_DBG[0] > 10:
                _GENERIC_DBG[0] = now
                rows = []
                for m in (msgs or [])[:12]:
                    if not isinstance(m, dict):
                        rows.append(["non-dict"])
                        continue
                    c = m.get("content")
                    txt = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
                    rows.append([m.get("role"), len(txt or ""),
                                 "PAYLOAD" in (txt or ""),
                                 "Готовые находки" in (txt or ""),
                                 (txt or "")[:60]])
                with open("/var/log/generic-debug.log", "a", encoding="utf-8") as fh:
                    fh.write(time.strftime("%H:%M:%S ") + json.dumps(rows, ensure_ascii=False) + "\\n")
        except Exception:
            pass
    return found'''
if "GENERIC_MARKER in (text or \"\"):\n            return True" in src and "_GENERIC_DBG" not in src:
    src = src.replace(OLD2, NEW2, 1)

# добавляем глобал для троттлинга диагностики
if "_GENERIC_DBG" not in src:
    anchor = "GENERIC_MARKER = \"[[GENERIC-SCAN]]\""
    if anchor not in src:
        print("FAIL: нет GENERIC_MARKER")
        sys.exit(1)
    src = src.replace(anchor, anchor + "\n_GENERIC_DBG = [0.0]", 1)

bak = SRC + ".bak-genmulti-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(SRC, bak)
open(SRC, "w", encoding="utf-8").write(src)
try:
    py_compile.compile(SRC, doraise=True)
except Exception as exc:  # noqa: BLE001
    shutil.copy2(bak, SRC)
    print("FAIL: py_compile:", exc)
    sys.exit(1)
print("OK: патч применён, бэкап", os.path.basename(bak), "sha", end=" ")
import hashlib
print(hashlib.sha256(open(SRC, "rb").read()).hexdigest()[:12])
