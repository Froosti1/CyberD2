#!/usr/bin/env python3
"""Переключатель профиля инструкций: миссия с маркером [[GENERIC-SCAN]]
получает AGENTS.generic.md, все остальные — обычный AGENTS.md.

Патч точечный, с проверкой единственности вхождений и бэкапом.
"""
import hashlib
import os
import py_compile
import shutil
import sys
import time

SHIM = "/opt/llm-shim/llm_shim.py"

OLD_CONST = '''AGENTS_PATH = "/root/.config/cyberstrike/AGENTS.md"
AGENTS_MARK = "Инструкции стенда (AGENTS.md)"
_AGENTS_CACHE = None
'''

NEW_CONST = '''AGENTS_PATH = "/root/.config/cyberstrike/AGENTS.md"
AGENTS_GENERIC_PATH = "/root/.config/cyberstrike/AGENTS.generic.md"
AGENTS_MARK = "Инструкции стенда (AGENTS.md)"
GENERIC_MARK = "[[GENERIC-SCAN]]"
_AGENTS_CACHE = None
_AGENTS_GENERIC_CACHE = None
'''

OLD_FUNC = '''def _agents_md():
    global _AGENTS_CACHE
    if _AGENTS_CACHE is None:
        try:
            with open(AGENTS_PATH, encoding="utf-8") as fh:
                _AGENTS_CACHE = fh.read().strip()
        except OSError:
            _AGENTS_CACHE = ""
    return _AGENTS_CACHE
'''

NEW_FUNC = '''def _has_generic_mark(msgs):
    """Маркер [[GENERIC-SCAN]] ставит шаблон миссии «дай только сайт»."""
    for m in msgs or []:
        if not isinstance(m, dict):
            continue
        c = m.get("content")
        txt = c if isinstance(c, str) else str(c or "")
        if GENERIC_MARK in txt:
            return True
    return False


def _agents_md(msgs=None):
    """Инструкции стенда: обычные или профиль сканирования сайта."""
    global _AGENTS_CACHE, _AGENTS_GENERIC_CACHE
    if msgs is not None and _has_generic_mark(msgs):
        if _AGENTS_GENERIC_CACHE is None:
            try:
                with open(AGENTS_GENERIC_PATH, encoding="utf-8") as fh:
                    _AGENTS_GENERIC_CACHE = fh.read().strip()
            except OSError:
                _AGENTS_GENERIC_CACHE = ""
        if _AGENTS_GENERIC_CACHE:
            return _AGENTS_GENERIC_CACHE, AGENTS_MARK
    if _AGENTS_CACHE is None:
        try:
            with open(AGENTS_PATH, encoding="utf-8") as fh:
                _AGENTS_CACHE = fh.read().strip()
        except OSError:
            _AGENTS_CACHE = ""
    return _AGENTS_CACHE, AGENTS_MARK
'''

OLD_CALL = "    extra, extra_mark = _agents_md(), AGENTS_MARK"
NEW_CALL = "    extra, extra_mark = _agents_md(msgs)"


def main():
    src = open(SHIM, encoding="utf-8").read()
    for old, new, label in (
        (OLD_CONST, NEW_CONST, "const"),
        (OLD_FUNC, NEW_FUNC, "func"),
        (OLD_CALL, NEW_CALL, "call"),
    ):
        n = src.count(old)
        if n != 1:
            print(f"ABORT: якорь {label} встречается {n} раз, ожидался 1")
            return 2
        src = src.replace(old, new)

    bak = SHIM + ".bak-generic-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SHIM, bak)

    tmp = SHIM + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(src)
    os.chmod(tmp, 0o644)
    os.replace(tmp, SHIM)

    try:
        py_compile.compile(SHIM, doraise=True)
    except py_compile.PyCompileError as exc:
        shutil.copy2(bak, SHIM)
        print(f"COMPILE_FAIL, откатил из {bak}: {exc}")
        return 3

    digest = hashlib.sha256(open(SHIM, "rb").read()).hexdigest()
    print(f"OK backup={bak}")
    print(f"sha256={digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
