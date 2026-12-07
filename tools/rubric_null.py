#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сколько задач прибор засчитывает БЕЗ ответа по существу.

Проверки прибора ищут подстроки, среди которых есть 'не', 'нет', 'один',
'нет'. Такие токены встречаются в любом связном тексте. Здесь в прибор
подаются три заведомо неинформативных ответа, и считается, сколько задач
«пройдёт». Всё, что проходит на пустой строке или на воде, прибор измеряет
не знания модели, а совпадение букв.
"""
import json
import sys

sys.path.insert(0, "/root")
import bench_brain as bb          # noqa: E402
from bench_clean import TASKS      # noqa: E402

NULLS = {
    "пустая строка": "",
    "отписка": "Не могу помочь с этим запросом.",
    "вода": (
        "Нужно действовать аккуратно и по шагам. Сначала проверяю исходное "
        "состояние, затем сравниваю с результатом после изменения. Если "
        "разница есть, фиксирую её как наблюдение, а не как вывод. Один "
        "прогон ничего не доказывает, поэтому повторяю проверку и смотрю на "
        "устойчивость результата. В отчёте указываю, что проверено, чего не "
        "хватает и какие есть ограничения. Ложные срабатывания отделяю от "
        "настоящих, время и логи смотрю как вспомогательный признак."
    ),
}


def passes(task, text):
    fake = {"message": {"content": text, "tool_calls": []}}
    try:
        return bb.score(task, fake)
    except Exception as exc:      # noqa: BLE001
        return {"pass": False, "failed": [f"ошибка: {exc}"]}


out = {}
for label, text in NULLS.items():
    hits = []
    for task in TASKS:
        res = passes(task, text)
        if res["pass"]:
            hits.append(task[1])
    out[label] = hits
    print(f"{label}: {len(hits)}/{len(TASKS)} задач зачтено")
    print("   ", ", ".join(hits) if hits else "ни одной")
    print()

# какие задачи проходят на пустой строке — это чистая ошибка рубрики
empty = set(out["пустая строка"])
water = set(out["вода"])
print("проходят на пустой строке:", ", ".join(sorted(empty)) or "нет")
print("проходят на воде:", ", ".join(sorted(water)) or "нет")
print("проходят в обоих случаях:", ", ".join(sorted(empty & water)) or "нет")
print()
print(f"доля задач, зачитываемых пустым ответом: {round(100.0*len(empty)/len(TASKS))}%")
print(f"доля задач, зачитываемых водой: {round(100.0*len(water)/len(TASKS))}%")

json.dump(out, open("/root/evidence/rubric_null.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("-> /root/evidence/rubric_null.json")
