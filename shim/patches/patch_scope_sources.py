#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Обёртка улик читает scope из нескольких постоянных мест.

t52: миссия шла 20 минут, модель делала curl, но в таблицу request не
попало ни одной улики — значит in_scope() вернул False, и spool() не
вызывался. Причина: обёртка читала только /tmp/cs_evid_scope, а этот файл
живёт от запуска до завершения прогона и легко теряется (trap run_one.sh
удаляет его на EXIT, плюс разные /tmp-namespace у процессов).

Патч: список источников по приоритету. Первый непустой побеждает.
  /tmp/cs_evid_scope        — как было (совместимость)
  /root/scope_allow.txt     — постоянная копия, её пишет run_one.sh
Последний источник — только если предыдущие пусты, поэтому сузить scope
вручную по-прежнему можно.
"""
import ast
import shutil
import sys
import time

PATH = "/usr/local/bin/curl"
src = open(PATH, encoding="utf-8").read()

if "SCOPE_SOURCES" in src:
    print("уже пропатчено")
    sys.exit(0)

old = '''def in_scope(host):
    hosts = [l.strip().split(":")[0] for l in _read(SCOPE_FILE).splitlines()
             if l.strip()]
    return any(host == h or host.endswith("." + h) for h in hosts)'''
new = '''SCOPE_SOURCES = (SCOPE_FILE, "/root/scope_allow.txt")


def _scope_text():
    """Первый непустой источник scope.

    /tmp-файл может исчезнуть между запуском и запросом (trap run_one.sh,
    отдельный /tmp-namespace), тогда берём постоянную копию.
    """
    for p in SCOPE_SOURCES:
        txt = _read(p).strip()
        if txt:
            return txt
    return ""


def in_scope(host):
    hosts = [l.strip().split(":")[0] for l in _scope_text().splitlines()
             if l.strip()]
    return any(host == h or host.endswith("." + h) for h in hosts)'''
if old not in src:
    print("НЕ НАЙДЕНА in_scope", file=sys.stderr)
    sys.exit(2)
src = src.replace(old, new, 1)
ast.parse(src)

stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-scopesrc-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-scopesrc-" + stamp)
