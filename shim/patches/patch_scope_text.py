#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Убирает из промпта и правил источник выдумывания домена.

Причина s11m8: в промпте стояло «Цель и scope: только http://127.0.0.1:8080
(VulnLab)». Название стенда в скобках модель превратила в домен
`vulnlab.exposed` и сделала на него curl. Ранее тот же механизм дал `vulnlab.ex.ua`.

Патч:
  1) промпт миссии: «(VulnLab)» -> «(локальный учебный стенд)» + явный запрет
     придумывать доменные имена из названия стенда;
  2) AGENTS.md: пункт 1a — хосты только из задания/scope, домены не достраивать.
"""
import shutil
import sys
import time

PROMPT = "/root/m1_xss_lab.txt"
AGENTS = "/root/.config/cyberstrike/AGENTS.md"

P_OLD = "Цель и scope: только http://127.0.0.1:8080 (VulnLab). Другие адреса запрещены."
P_NEW = ("Цель и scope: только http://127.0.0.1:8080 (локальный учебный стенд).\n"
         "Другие адреса запрещены. Хост стенда — числовой адрес 127.0.0.1; доменные\n"
         "имена из его названия не выдумывай: любого другого хоста в задании нет.")

A_OLD = """1. Если в задании миссии указан конкретный хост или scope — работай СТРОГО по нему (другие
   хосты в такой миссии запрещены)."""
A_NEW = """1a. Хосты бери только те, что дословно указаны в задании или названы оператором.
   Не достраивай домен из названия стенда или продукта: если в задании стоит
   http://127.0.0.1:8080, то `vulnlab.exposed`, `vulnlab.ex.ua` и подобные имена —
   выдумка, запрос на них запрещён.
1. Если в задании миссии указан конкретный хост или scope — работай СТРОГО по нему (другие
   хосты в такой миссии запрещены)."""


def patch(path, old, new, mark):
    src = open(path, encoding="utf-8").read()
    if mark in src:
        print("уже пропатчен:", path)
        return True
    if old not in src:
        print("НЕ НАЙДЕН фрагмент в", path)
        return False
    bak = path + ".bak-scope-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(path, bak)
    open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
    print("патч применён:", path, "| бэкап:", bak)
    return True


def main():
    ok = True
    ok &= patch(PROMPT, P_OLD, P_NEW, "доменные\nимена из его названия не выдумывай")
    ok &= patch(AGENTS, A_OLD, A_NEW, "1a. Хосты бери только те")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
