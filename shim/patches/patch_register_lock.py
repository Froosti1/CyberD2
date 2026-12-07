#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Устраняет гонку при регистрации: два потока шима вставляли дубль.

t50: fi, sqli, upload получили по две строки с одинаковым шаблонным
описанием. Это не модель и не панель — обе строки создал
_sql_register_vuln: проверка «уже есть» и вставка не были атомарны, а
ThreadingHTTPServer обрабатывает запросы параллельно (хук на входе хода и
хук на финале могли сработать одновременно).

Решение: один замок на проверку+вставку внутри _sql_register_vuln.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

if "_REG_LOCK" in src:
    print("уже пропатчено")
    sys.exit(0)

# 1. замок рядом с шаблонами отчётов
anchor = "_FORCE_SQL_STATE = {}\n"
if anchor not in src:
    print("НЕ НАЙДЕН _FORCE_SQL_STATE", file=sys.stderr)
    sys.exit(2)
src = src.replace(
    anchor,
    anchor + '\n# Регистрация идёт из нескольких потоков: проверку «уже есть» и\n'
             '# вставку нельзя разносить (t50: два дубля на один модуль).\n'
             '_REG_LOCK = threading.Lock()\n',
    1)

# 2. тело _sql_register_vuln под замком
old_head = '''    path = "/vulnerabilities/%s/" % mod
    try:
        con = sqlite3.connect(SHIM_DB, timeout=5)
    except Exception:
        return None
    try:
'''
new_head = '''    path = "/vulnerabilities/%s/" % mod
    with _REG_LOCK:
        return _sql_register_vuln_locked(sid, mod, rid, meta, title, cwe,
                                         sev, cvss, desc, lvl)


def _sql_register_vuln_locked(sid, mod, rid, meta, title, cwe, sev, cvss,
                              desc, lvl):
    """Тело регистрации; вызывается только под _REG_LOCK."""
    path = "/vulnerabilities/%s/" % mod
    try:
        con = sqlite3.connect(SHIM_DB, timeout=5)
    except Exception:
        return None
    try:
'''
if old_head not in src:
    print("НЕ НАЙДЕНО начало _sql_register_vuln", file=sys.stderr)
    sys.exit(3)
src = src.replace(old_head, new_head, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-reglock-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched %s backup=%s delta=+%d"
      % (PATH, PATH + ".bak-reglock-" + stamp, len(src) - len(orig)))
