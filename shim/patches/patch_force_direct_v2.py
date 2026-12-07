#!/usr/bin/env python3
"""Правка force_report_direct: cvss_score и ротация модулей.

Причина: t39 показал 2 инъекции force_direct (fi), но ни одна не исполнилась.
Шаблон отдавал поле "cvss", тогда как схема инструмента требует "cvss_score"
(рабочий вызов модели содержит именно cvss_score). Панель отбрасывала вызов
без ошибки. Второй дефект: pend[0] заклинивал на первом модуле, поэтому
upload/sqli/weak_id не получали шанса.
"""
import re
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

# 1. cvss -> cvss_score в аргументах синтезированного отчёта
bad = '        "cvss": cvss,\n'
good = '        "cvss_score": cvss,\n'
if bad in src:
    src = src.replace(bad, good, 1)
elif good in src:
    print("cvss_score уже стоит")
else:
    print("НЕ НАЙДЕНО поле cvss", file=sys.stderr)
    sys.exit(2)

# 2. Ротация: счётчик попыток на модуль, выбираем наименее пытавшийся
anchor = '_FORCE_REPORT_STATE = {}\n'
if '_FORCE_DIRECT_TRIES' not in src:
    src = src.replace(
        anchor,
        anchor + '_FORCE_DIRECT_TRIES = {}\n',
        1)

old = """    pend = _impact_modules_unreported(sid)
    if not pend:
        return None
    mod = pend[0]
    path = "/vulnerabilities/%s/" % mod
"""
new = """    pend = _impact_modules_unreported(sid)
    if not pend:
        return None
    # Ротация: если предыдущий модуль так и не зарегистрирован, не
    # заклиниваем на нём — берём тот, по которому попыток меньше.
    mod = min(pend, key=lambda m: (_FORCE_DIRECT_TRIES.get(sid + "|" + m, 0),
                                   pend.index(m)))
    _FORCE_DIRECT_TRIES[sid + "|" + mod] = \\
        _FORCE_DIRECT_TRIES.get(sid + "|" + mod, 0) + 1
    path = "/vulnerabilities/%s/" % mod
"""
if old not in src:
    print("НЕ НАЙДЕН блок выбора модуля", file=sys.stderr)
    sys.exit(3)
src = src.replace(old, new, 1)

if src == orig:
    print("изменений нет")
    sys.exit(0)

stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-fd2-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-fd2-" + stamp)
