#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Идемпотентность _sql_register_vuln без зависимости от хвостового слэша.

t47: шим записал exec по улике, а модель ниже зарегистрировала тот же модуль
своим отчётом — в базе две строки на один endpoint (/vulnerabilities/exec/
и /vulnerabilities/exec). Проверка существования сравнивала строки буквально.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()

if 'rtrim(endpoint' in src:
    print("уже пропатчено")
    sys.exit(0)

old = '''        have = con.execute(
            "select id from vulnerability where session_id=? and endpoint=?",
            (sid, path)).fetchone()'''
new = '''        have = con.execute(
            "select id from vulnerability where session_id=?"
            " and rtrim(coalesce(endpoint,''), '/') = ?",
            (sid, path.rstrip("/"))).fetchone()'''
if old not in src:
    print("НЕ НАЙДЕНА проверка существования", file=sys.stderr)
    sys.exit(2)
src = src.replace(old, new, 1)
ast.parse(src)

stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak- dedupe-".replace(" ", "") + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-dedupe-" + stamp)
