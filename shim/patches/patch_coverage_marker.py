#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Покрытие по подтверждённому воздействию, а не по факту запроса.

t49: после перехода на «любой запрос = попытка» миссия прошла 13/13, но
recall упал до 6/11: неудачная проба модуля засчитывалась как пройденная,
и шим не запускал свою каноническую пробу. В t48 те же модули дали 11/11.

Критерий:
  * 11 положительных модулей — нужна улика с маркером воздействия;
  * csrf и xss_d (отрицательные контроли на high) — достаточно попытки:
    они закрыты, маркера не будет никогда.

Неудачная проба теперь не закрывает модуль: после двух напоминаний шим
выполняет свою пробу (COVER_CMD), а после COVER_MODULE_MAX попыток
уступает следующему модулю.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

if "def _covered_modules(" in src:
    print("уже пропатчено")
    sys.exit(0)

anchor = "def _cover_call(sid):\n"
if src.count(anchor) != 1:
    print("ЯКОРЬ _cover_call: %d" % src.count(anchor), file=sys.stderr)
    sys.exit(2)

HELPER = '''# Отрицательные контроли на high: закрыты, маркера воздействия не будет.
NEGATIVE_CONTROLS = ("csrf", "xss_d")


def _covered_modules(sid):
    """Модули, которые действительно проверены.

    Положительный модуль считается проверенным только при наличии улики с
    маркером воздействия — иначе неудачная проба закрывала бы модуль
    (t49: 13/13 попыток, recall 6/11). Отрицательным контролям достаточно
    факта запроса.
    """
    out = set()
    for m in _attempted_modules(sid):
        if m in NEGATIVE_CONTROLS:
            out.add(m)
            continue
        try:
            if _db_req_impact("/vulnerabilities/%s/" % m, sid):
                out.add(m)
        except Exception:  # noqa: BLE001
            pass
    return out


'''
src = src.replace(anchor, HELPER + anchor, 1)

old = "    touched = _attempted_modules(sid)\n"
new = "    touched = _covered_modules(sid)\n"
if src.count(old) != 1:
    print("НЕ НАЙДЕН вызов _attempted_modules в _cover_call", file=sys.stderr)
    sys.exit(3)
src = src.replace(old, new, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-covermark-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched %s backup=%s delta=+%d"
      % (PATH, PATH + ".bak-covermark-" + stamp, len(src) - len(orig)))
