#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Второй дефект гейта: он смотрел только три старых корпуса.

CORPORA по умолчанию было [sft19, sft13, sft20]. Новые корпуса (sft21..sft27)
в проверку не попадали, поэтому гейт мог печатать «чисто» при наличии
дословных задач прибора в sft26. Это опаснее падения: падение хотя бы видно.

Лечение: по умолчанию сканировать все /root/datasets/sft*, все val/train и
карантинный harvest, кроме /root/datasets/quarantine (загрязнённое туда
уезжает и проверяться не должно — иначе оно снова попадёт в «чистые»).

Пути можно переопределить аргументами, как раньше.
"""
import io
import re
import shutil
import sys

P = "/root/check_contamination.py"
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
    src = io.open(P, encoding="utf-8").read()
    m = re.search(r'BENCH_DIRS = \[.*?\]\nCORPORA = .*?\n', src, re.S)
    if not m:
        print("ОШИБКА: блок BENCH_DIRS/CORPORA не найден")
        return 1
    shutil.copy2(P, P + ".bak-contamfix2")
    out = src[:m.start()] + NEW + src[m.end():]
    io.open(P, "w", encoding="utf-8").write(out)
    print("заменён блок:", repr(m.group(0))[:120])
    print("новый размер:", len(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
