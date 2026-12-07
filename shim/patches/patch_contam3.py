#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Второй дефект гейта, аккуратная версия.

Предыдущая попытка оборвала многострочный список CORPORA на первом переводе
строки и оставила висячую строку — файл не собирался. Здесь шаблон жадно
захватывает весь список до закрывающей квадратной скобки.

Порядок: восстановить из .bak-contamfix2 (состояние после первой правки,
где bench_questions уже читает bench_clean.TASKS), затем заменить блок.
"""
import io
import re
import shutil
import sys

P = "/root/check_contamination.py"
BAK = P + ".bak-contamfix2"

NEW = '''def _all_corpora():
    """Все корпуса, кроме карантина."""
    import glob as _glob
    out = []
    for _p in sorted(_glob.glob("/root/datasets/sft*")):
        if os.path.isdir(_p) and "quarantine" not in _p:
            out.append(_p)
    if os.path.isdir("/root/datasets/harvest"):
        out.append("/root/datasets/harvest")
    return out


BENCH_DIRS = ["/root/evidence/frozen1024"]
CORPORA = sys.argv[1:] or _all_corpora()
'''


def main():
    # откат к состоянию до сломанной правки
    if not re.search(r"CORPORA = sys\.argv\[1:\] or \[.*?\]", io.open(BAK, encoding="utf-8").read(), re.S):
        print("ОШИБКА: в бэкапе нет ожидаемого CORPORA")
        return 1
    shutil.copy2(BAK, P)

    src = io.open(P, encoding="utf-8").read()
    pat = re.compile(r"BENCH_DIRS = \[[^\]]*\]\s*\nCORPORA = sys\.argv\[1:\] or \[.*?\]\s*\n", re.S)
    m = pat.search(src)
    if not m:
        print("ОШИБКА: блок не найден даже жадно")
        return 1
    out = src[:m.start()] + NEW + src[m.end():]
    io.open(P, "w", encoding="utf-8").write(out)
    print("захвачено символов:", len(m.group(0)))
    print("новый размер:", len(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
