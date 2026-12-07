#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Аудит самой рубрики прибора: насколько надёжны её проверки.

Проверка C-T1 зачлась по подстроке "id" — двух буквам, которые случайно
встречаются в английских словах. Значит часть баллов прибора набирается не
знанием модели, а совпадением букв. Здесь перебираются все проверки и
помечаются те, что опираются на короткие строки: такие проверки надо
переписать, иначе замеры несопоставимы между прогонами.
"""
import sys

sys.path.insert(0, "/root")
from bench_clean import TASKS      # noqa: E402

SHORT = 4          # токены короче этого числа символов считаем рискованными


def check_tokens(chk):
    """Достаёт все строки-токены из проверки любой формы."""
    out = []
    if isinstance(chk, str):
        return [chk]
    if isinstance(chk, dict):
        for v in chk.values():
            out.extend(check_tokens(v))
    elif isinstance(chk, (list, tuple)):
        for v in chk:
            out.extend(check_tokens(v))
    return out


risky = []
print(f"{'задача':8} {'короткий токен':16} символы")
print("-" * 44)
for task in TASKS:
    cat, tid, prompt, use_tools, checks = task
    for chk in checks:
        for tok in check_tokens(chk):
            t = tok.strip().lower()
            if 0 < len(t) <= SHORT:
                risky.append((tid, tok))
                print(f"{tid:8} {tok!r:16} {len(t)}")

print()
print(f"задач всего: {len(TASKS)}")
print(f"рискованных проверок: {len(risky)} у {len({r[0] for r in risky})} задач")
print(f"доля задач с рискованной проверкой: "
      f"{round(100.0 * len({r[0] for r in risky}) / len(TASKS))}%")

print("\nпроверки задачи C-T1 целиком:")
for task in TASKS:
    if task[1] == "C-T1":
        for chk in task[4]:
            print("  ", chk)
