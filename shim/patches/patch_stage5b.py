#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Этап 5b: для немиссионных запросов — только короткие правила вердикта.

Замер после 5a: 2/12 (было 5/12), мета-ответы 33% (было 67%). Разбор ответов
показал две причины:
  1) остался CONTRACT «обычный текст — только итоговый отчёт», и модель
     продолжала отвечать в рамке отчёта («Верстаю отчёт…», «Писать так…»);
  2) в JUDGE_RULES стояли слова-приманки «по правилу чисел», «писать так» —
     модель их цитировала, хотя это был запрет.
Теперь для немиссионных запросов CONTRACT и AGENTS.md не вклеиваются вовсе,
а JUDGE_RULES сформулированы как прямое указание ответить текстом.
"""
import py_compile
import re
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
OLD_BRANCH = (
    "    if _is_mission(msgs):\n"
    "        extra, extra_mark = _agents_md(), AGENTS_MARK\n"
    "        extra_header = \"\\n\\n# Инструкции стенда (AGENTS.md)\\n\"\n"
    "    else:\n"
    "        extra, extra_mark = JUDGE_RULES, JUDGE_MARK\n"
    "        extra_header = \"\\n\\n# Правила вердикта (кратко)\\n\"\n"
)
NEW_BRANCH = (
    "    if not _is_mission(msgs):\n"
    "        _inject_judge_rules(msgs)\n"
    "        return\n"
    "    extra, extra_mark = _agents_md(), AGENTS_MARK\n"
    "    extra_header = \"\\n\\n# Инструкции стенда (AGENTS.md)\\n\"\n"
)

HELPER = '''

def _inject_judge_rules(msgs):
    """Компактные правила вердикта вместо 30 КБ стендовых инструкций.

    Только для немиссионных запросов: вопрос про вердикт не должен получать
    MISSION-CONTRACT и RULE-NUMBERS, иначе модель их пересказывает вместо
    ответа (измерено: 67-75% мета-ответов).
    """
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":
            c = m.get("content")
            if not isinstance(c, str):
                c = str(c or "")
            if JUDGE_MARK not in c:
                c += "\\n\\n" + JUDGE_RULES
            m["content"] = c
            return
    msgs.insert(0, {"role": "system", "content": JUDGE_RULES})

'''

NEW_RULES = '''JUDGE_RULES = (
    "[[JUDGE-RULES]]\\n"
    "Ответ на вопрос о вердикте — короткий текст, инструменты не вызывай.\\n"
    "Начни строкой «Вердикт: ...», затем одна строка причины с числами.\\n"
    "- Все числа равны → «Вердикт: не подтверждено».\\n"
    "- Код и размер изменились вместе (0 Б и 500 после payload) → «Вердикт: разница есть»,\\n"
    "  это error-based сигнал.\\n"
    "- Сигналы расходятся: payload≠baseline при true=false; разные коды при равном размере;\\n"
    "  baseline отличается, а boolean-пара совпадает → «Вердикт: противоречиво, перепроверить».\\n"
    "- Пустое тело, таймаут, 403 без контроля → «Вердикт: не проверено», нужен контроль."
)
'''

src = open(PATH, encoding="utf-8").read()
if "_inject_judge_rules" in src:
    print("уже пропатчено 5b")
    sys.exit(0)
if OLD_BRANCH not in src:
    print("НЕ НАЙДЕН блок 5a")
    sys.exit(2)

bak = PATH + ".bak-stage5b-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, bak)

out = src.replace(OLD_BRANCH, NEW_BRANCH, 1)
m = re.search(r"JUDGE_RULES = \(.*?\n\)\n", out, re.S)
if not m:
    print("НЕ НАЙДЕН блок JUDGE_RULES")
    sys.exit(2)
out = out[:m.start()] + NEW_RULES + out[m.end():]
out = out.replace('JUDGE_MARK = "[[JUDGE-RULES]]"\n',
                  'JUDGE_MARK = "[[JUDGE-RULES]]"\n' + HELPER, 1)
open(PATH, "w", encoding="utf-8").write(out)

try:
    py_compile.compile(PATH, doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(bak, PATH)
    print("СИНТАКСИС СЛОМАН, откат:", exc)
    sys.exit(3)

print("было %d Б, стало %d Б" % (len(src), len(out)))
print("бэкап:", bak)
print("ветка немиссионная:", "_inject_judge_rules(msgs)" in out)
print("приманок нет:", "по правилу чисел" not in out.split("JUDGE_RULES = (")[1][:900])
