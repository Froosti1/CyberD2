#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Добавляет класс маркера xss в обёртку улик и в шим.

Причина: t44 — xss_r и xss_s отражали payload без экранирования, но
обёртка /usr/local/bin/curl вообще не имела класса xss в MARKERS, поэтому
улика не получала impact=. Шим знал класс xss, но с узким шаблоном
"<svg onload=alert(1)>", который не совпадает с используемым payload
"<img src=x onerror=alert(1)>".

После патча:
  обёртка пишет [IMPACT xss] и impact=xss в строку улики;
  шим признаёт xss по img/onerror, svg/onload и script/alert.
"""
import ast
import shutil
import sys
import time

WRAP = "/usr/local/bin/curl"
SHIM = "/opt/llm-shim/llm_shim.py"
stamp = time.strftime("%Y%m%d-%H%M%S")
changed = []

# --- 1. обёртка улик ---
w = open(WRAP, encoding="utf-8").read()
old_w = '''    ("weak_id", r"(?i)set-cookie:\\s*dvwaSession=[0-9a-f]{32}"),
)'''
new_w = '''    ("weak_id", r"(?i)set-cookie:\\s*dvwaSession=[0-9a-f]{32}"),
    # t44: xss_r/xss_s отражали payload, но класса xss в таблице не было —
    # улика не получала impact= ни при каком ответе (нашлось на разборе t44).
    ("xss", r"<img[^>]+onerror=|<svg[^>]+onload=|<script>alert\\("),
)'''
if '("xss"' in w:
    print("обёртка: класс xss уже есть")
elif old_w in w:
    shutil.copy2(WRAP, WRAP + ".bak-xss-" + stamp)
    open(WRAP, "w", encoding="utf-8").write(w.replace(old_w, new_w, 1))
    ast.parse(new_w and open(WRAP, encoding="utf-8").read())
    changed.append(WRAP)
else:
    print("обёртка: НЕ НАЙДЕН блок MARKERS", file=sys.stderr)
    sys.exit(2)

# --- 2. шим ---
s = open(SHIM, encoding="utf-8").read()
old_s = '    "xss": r"<svg onload=alert\\(1\\)>|alert\\(1\\)</script>",'
new_s = '    "xss": r"<img[^>]+onerror=|<svg[^>]+onload=|<script>alert\\(",'
if new_s in s:
    print("шим: шаблон xss уже широкий")
elif old_s in s:
    shutil.copy2(SHIM, SHIM + ".bak-xss-" + stamp)
    s = s.replace(old_s, new_s, 1)
    ast.parse(s)
    open(SHIM, "w", encoding="utf-8").write(s)
    changed.append(SHIM)
else:
    print("шим: НЕ НАЙДЕН шаблон xss", file=sys.stderr)
    sys.exit(3)

print("patched:", ", ".join(changed) if changed else "нет изменений")
