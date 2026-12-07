#!/usr/bin/env python3
"""Стартовая подсказка для миссий «дай только сайт».

Обычный NOSTART велит модели «сделай baseline цели одной командой» — из-за этого
модель в generic-миссии вместо шага 1 шаблона начинала свои curl-grep. Для
миссий с маркером [[GENERIC-SCAN]] подсказка должна требовать ровно ту команду,
что записана в шаге 1 задания.
"""
import hashlib
import os
import py_compile
import shutil
import sys
import time

SHIM = "/opt/llm-shim/llm_shim.py"

OLD = '''NOSTART_MARK = "[[NOSTART]]"
'''
NEW = '''NOSTART_MARK = "[[NOSTART]]"
NOSTART_GENERIC = (
    "[[NOSTART]]\\n"
    "Результатов инструмента на этом ходу ещё нет. Блокировку может объявить "
    "только инструмент — своим выводом; здесь такого вывода нет. "
    "Следующий ответ — вызов bash с ровно той командой, которая записана в шаге 1 "
    "задания, без своих замен, без других URL и без дополнительных проверок. "
    "Фразы «повтор команды», «DEDUPE-GATE», «команда заблокирована» писать нельзя: "
    "это выдумка."
)
'''

OLD_CALL = '''    nostart = NOSTART if _no_tool_results(msgs) else ""'''
NEW_CALL = '''    if _no_tool_results(msgs):
        nostart = NOSTART_GENERIC if _has_generic_mark(msgs) else NOSTART
    else:
        nostart = ""'''


def main():
    src = open(SHIM, encoding="utf-8").read()
    for old, new, label in ((OLD, NEW, "const"), (OLD_CALL, NEW_CALL, "call")):
        n = src.count(old)
        if n != 1:
            print(f"ABORT: якорь {label} встречается {n} раз, ожидался 1")
            return 2
        src = src.replace(old, new)

    bak = SHIM + ".bak-nostart-" + time.strftime("%Y%m%d-%H%M%S")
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
        print(f"COMPILE_FAIL, откатил: {exc}")
        return 3

    print(f"OK backup={bak}")
    print("sha256=" + hashlib.sha256(open(SHIM, "rb").read()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
