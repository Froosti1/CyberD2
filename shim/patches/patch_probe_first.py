#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Шим выполняет каноническую пробу модуля с первого напоминания.

t47/t50/t51: гейт покрытия называл модуль (COVER_NEXT), а пробу выполнял
только со второго раза. Слабые прогоны заканчивались раньше (модель
уходила в текст, панель завершала миссию на 4 модулях из 13), и проба не
успевала выполниться: t51 — 13 запросов, reach 30.8%, recall 27.3%.

Теперь проба выполняется сразу (SHIM_COVER_PROBE_FROM=1 по умолчанию):
модель получает реальный результат и может отчитаться, а хук регистрации
всё равно зафиксирует подтверждённое. Порог настраиваемый, чтобы можно
было вернуть старое поведение (2) для сравнения «модель сама / шим помог».
"""
import ast
import os
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

if "COVER_PROBE_FROM" in src:
    print("уже пропатчено")
    sys.exit(0)

a0 = 'COVER_MODULE_MAX = max(1, int(os.environ.get(\n'
if a0 not in src:
    print("НЕ НАЙДЕН COVER_MODULE_MAX", file=sys.stderr)
    sys.exit(2)
# вставляем константу после блока COVER_MODULE_MAX
marker = '    "SHIM_COVER_MODULE_MAX", "4") or 4))\n'
if marker not in src:
    print("НЕ НАЙДЕН хвост COVER_MODULE_MAX", file=sys.stderr)
    sys.exit(3)
src = src.replace(
    marker,
    marker + '\n# С какой попытки шим выполняет пробу сам. 1 — сразу: слабые\n'
             '# прогоны не успевают дойти до второй попытки (t51).\n'
             'COVER_PROBE_FROM = max(1, int(os.environ.get(\n'
             '    "SHIM_COVER_PROBE_FROM", "1") or 1))\n',
    1)

old = "    if per[nxt] >= 2 and nxt in COVER_CMD:\n"
new = "    if per[nxt] >= COVER_PROBE_FROM and nxt in COVER_CMD:\n"
if src.count(old) != 1:
    print("НЕ НАЙДЕН порог пробы: %d" % src.count(old), file=sys.stderr)
    sys.exit(4)
src = src.replace(old, new, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-probefirst-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched %s backup=%s delta=+%d"
      % (PATH, PATH + ".bak-probefirst-" + stamp, len(src) - len(orig)))
