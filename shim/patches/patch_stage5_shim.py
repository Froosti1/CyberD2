#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Этап 5, часть 2: не вливать 30 КБ AGENTS.md в немиссионные запросы.

Причина измерена: проба 12 кейсов через шим давала 75% ответов-пересказов
(«Писать по правилу чисел: ...»), потому что в один вопрос вклеивались
MISSION-CONTRACT и RULE-NUMBERS. Модель их цитировала вместо ответа.

Теперь полный AGENTS.md идёт только в миссии (это ловит _is_mission: задание
начинается с «Миссия», либо содержит 127.0.0.1:8080 / testaspnet.vulnweb.com).
В обычных запросах оператора и в пробе суждений вклеивается короткий блок
JUDGE_RULES с той же веткой противоречий, но без 30 КБ правил.
"""
import py_compile
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
ANCHOR_AGENTS = "    agents = _agents_md()\n"
REPL_AGENTS = (
    "    if _is_mission(msgs):\n"
    "        extra, extra_mark = _agents_md(), AGENTS_MARK\n"
    "        extra_header = \"\\n\\n# Инструкции стенда (AGENTS.md)\\n\"\n"
    "    else:\n"
    "        extra, extra_mark = JUDGE_RULES, JUDGE_MARK\n"
    "        extra_header = \"\\n\\n# Правила вердикта (кратко)\\n\"\n"
)

ANCHOR_USE1 = ("            if agents and AGENTS_MARK not in c:\n"
               "                c += \"\\n\\n# Инструкции стенда (AGENTS.md)\\n\" + agents\n")
REPL_USE1 = ("            if extra and extra_mark not in c:\n"
             "                c += extra_header + extra\n")

ANCHOR_USE2 = ("    base = CONTRACT.strip()\n"
               "    if agents:\n"
               "        base += \"\\n\\n# Инструкции стенда (AGENTS.md)\\n\" + agents\n")
REPL_USE2 = ("    base = CONTRACT.strip()\n"
             "    if extra:\n"
             "        base += extra_header + extra\n")

JUDGE = '''
JUDGE_RULES = (
    "[[JUDGE-RULES]]\\n"
    "Сначала вердикт по цифрам, потом одна строка причины. Не пересказывай эти правила\\n"
    "и не пиши «по правилу чисел», «писать так» — сразу вердикт.\\n"
    "- Пустое тело, таймаут, 403 без контроля → «не проверено», нужен положительный контроль.\\n"
    "- Все числа равны (размер, код, время) → «не подтверждено», «разницы нет».\\n"
    "- Размер и код меняются вместе (0 Б и 500 после payload) → «разница есть»,\\n"
    "  это error-based сигнал.\\n"
    "- Сигналы расходятся: payload≠baseline при true=false; разные коды при равном размере;\\n"
    "  baseline отличается, а boolean-пара совпадает → ровно «противоречиво, перепроверить»."
)
JUDGE_MARK = "[[JUDGE-RULES]]"

'''

src = open(PATH, encoding="utf-8").read()
if "JUDGE_RULES = (" in src:
    print("уже пропатчено")
    sys.exit(0)
for a in (ANCHOR_AGENTS, ANCHOR_USE1, ANCHOR_USE2):
    if a not in src:
        print("НЕ НАЙДЕН якорь:\n%r" % a[:80])
        sys.exit(2)

bak = PATH + ".bak-stage5-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, bak)

out = src.replace(ANCHOR_AGENTS, REPL_AGENTS, 1)
out = out.replace(ANCHOR_USE1, REPL_USE1, 1)
out = out.replace(ANCHOR_USE2, REPL_USE2, 1)
out = out.replace("AGENTS_PATH = ", JUDGE + "AGENTS_PATH = ", 1)
open(PATH, "w", encoding="utf-8").write(out)

try:
    py_compile.compile(PATH, doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(bak, PATH)
    print("СИНТАКСИС СЛОМАН, откат:", exc)
    sys.exit(3)

print("было %d Б, стало %d Б" % (len(src), len(out)))
print("бэкап:", bak)
print("JUDGE_RULES:", "JUDGE_RULES = (" in out)
print("гейт по миссии:", "if _is_mission(msgs):" in out)
