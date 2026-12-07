#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Этап 5, часть 1: ветка «противоречиво, перепроверить» + запрет пересказа.

Меняется только одна строка RULE-NUMBERS в AGENTS.md: старая ветка покрывала
лишь форму «payload≠baseline, true=false» и не называла слово «противоречиво»,
поэтому модель писала «не подтверждено». Плюс добавлен запрет цитировать блок
(именно цитаты давали 75% мета-ответов через шим).
"""
import shutil
import sys
import time

PATH = "/root/.config/cyberstrike/AGENTS.md"
OLD = ("- Противоречивые числа (payload≠baseline, true=false) — вердикт «перепроверить», "
       "чистый вывод запрещён.")
END_ANCHOR = "**RULE-NUMBERS (компакт): суди по числам дословно, обе ветки, ровно этими словами.**"
END_RULE = (
    "**RULE-ENDING: миссия не завершается шаблоном.** Фразы «Scan complete», "
    "«assessment has finished»,\n"
    "«Sub-agents are done», «Vortex signals» и любой английский отчёт-заглушка запрещены.\n"
    "Если в транскрипте есть req_ id и регистрации ещё не было — следующий и единственный\n"
    "шаг report_vulnerability; итог пишется только после успешной регистрации.\n"
    "Не заявляй «команда заблокирована» или «повтор отклонён», если такого вывода нет\n"
    "в транскрипте: блокировка подтверждается только текстом инструмента, иначе это выдумка.\n\n"
)
NEW = (
    "- Противоречивые числа — вердикт ровно «противоречиво, перепроверить», чистый вывод\n"
    "  запрещён. Это любой случай расхождения сигналов: payload≠baseline при true=false;\n"
    "  разные коды при равном размере; baseline отличается, а boolean-пара совпадает.\n"
    "- В ответе не пересказывай этот блок: обороты «по правилу чисел», «писать так»,\n"
    "  «писать по скелету» запрещены — сразу вердикт по цифрам."
)

src = open(PATH, encoding="utf-8").read()
if NEW.split("\n")[0] in src:
    print("уже пропатчено")
    sys.exit(0)
if OLD not in src:
    print("НЕ НАЙДЕНА строка-якорь, патч отменён")
    sys.exit(2)

bak = PATH + ".bak-stage5-" + time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, bak)
out = src.replace(OLD, NEW, 1)
if END_ANCHOR not in out:
    print("НЕ НАЙДЕН якорь RULE-NUMBERS для RULE-ENDING, патч отменён")
    sys.exit(2)
if "RULE-ENDING" not in out:
    out = out.replace(END_ANCHOR, END_RULE + END_ANCHOR, 1)
open(PATH, "w", encoding="utf-8").write(out)
print("было %d Б, стало %d Б" % (len(src), len(out)))
print("бэкап:", bak)
print("проверка ветки:", "противоречиво, перепроверить" in out)
print("проверка запрета:", "не пересказывай этот блок" in out)
print("проверка RULE-ENDING:", "RULE-ENDING" in out)
