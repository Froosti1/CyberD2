#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч 8a: на ходу, где в контексте нет ни одного результата инструмента,
модель не может объявлять блокировку. Причина: 4 из 19 миссий 02.12 дали
0 шагов, и в двух из них первый же ответ содержал выдуманный текст
«Повтор команды отклонён шимом... 17 раз», «nmap -p 80 повторена более
двух раз, блокировка 12 часов». Ни одного вызова инструмента при этом
не было, гейт шима не срабатывал.

Патч добавляет в ведущее system-сообщение (только для миссионных запросов)
блок [[NOSTART]] с фактическим утверждением: результатов инструмента нет,
значит и объявленной инструментом блокировки быть не может.
"""
import hashlib
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
MARK = "[[NOSTART]]"

NOSTART_BLOCK = '''

NOSTART_MARK = "[[NOSTART]]"
NOSTART = (
    "[[NOSTART]]\\n"
    "В этом контексте нет ни одного результата инструмента (сообщений role=tool). "
    "Блокировку может объявить только инструмент — своим выводом. Здесь такого вывода нет. "
    "Поэтому фразы «повтор команды», «DEDUPE-GATE», «команда заблокирована», "
    "«блокировка на 12 часов», «инструменты отключены», «находка уже зарегистрирована» "
    "на этом ходу писать нельзя: это выдумка. Следующий ответ — вызов bash: "
    "baseline цели из задания, одной командой, с кодом и размером ответа."
)


def _no_tool_results(msgs):
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "tool":
            return False
    return True

'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if MARK in src:
        print("уже пропатчен")
        return 0
    anchor = 'def inject_contract(data):'
    if anchor not in src:
        print("НЕ НАЙДЕН anchor inject_contract")
        return 1
    src = src.replace(anchor, NOSTART_BLOCK.strip("\n") + "\n\n\n" + anchor, 1)

    old_loop = '''    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":
            c = m.get("content")
            if not isinstance(c, str):
                c = str(c or "")
            if CONTRACT_MARK not in c:
                c += CONTRACT
            if extra and extra_mark not in c:
                c += extra_header + extra
            m["content"] = c
            return
    base = CONTRACT.strip()
    if extra:
        base += extra_header + extra
    msgs.insert(0, {"role": "system", "content": base})'''
    new_loop = '''    nostart = NOSTART if _no_tool_results(msgs) else ""
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":
            c = m.get("content")
            if not isinstance(c, str):
                c = str(c or "")
            if CONTRACT_MARK not in c:
                c += CONTRACT
            if extra and extra_mark not in c:
                c += extra_header + extra
            if nostart and NOSTART_MARK not in c:
                c += "\\n\\n" + nostart
            m["content"] = c
            if nostart:
                _policy_log("nostart_hint", "no tool results in context")
            return
    base = CONTRACT.strip()
    if extra:
        base += extra_header + extra
    if nostart:
        base += "\\n\\n" + nostart
    if nostart:
        _policy_log("nostart_hint", "no tool results, inserted system msg")
    msgs.insert(0, {"role": "system", "content": base})'''
    if old_loop not in src:
        print("НЕ НАЙДЕН блок вставки system-сообщения")
        return 1
    src = src.replace(old_loop, new_loop, 1)

    bak = SRC + ".bak-nostart-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
