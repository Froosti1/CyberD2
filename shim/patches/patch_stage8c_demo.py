#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч 8c: удаляет из запроса встроенный демо-пример панели.

Панель добавляет в каждую сессию образец вызова инструмента:
  user:      "Check if port 80 is open on 10.0.0.1"
  assistant: tool_calls=[bash nmap ...]
  tool:      "PORT   STATE SERVICE\n80/tcp open  http"
  assistant: "Port 80 is open and running HTTP on 10.0.0.1."

Последствия (наблюдено 03.12):
  * _no_tool_results() видит tool-сообщение и не включает поправку [[NOSTART]];
  * модель считает пример своей прошлой работой: «nmap -p 80 повторена более
    двух раз», «Повтор команды отклонён шимом... 17 раз» — и не начинает миссию;
  * в s8m2 модель буквально выполнила nmap -p 80 10.0.0.1 — вне scope задания.

Патч вырезает эту четвёрку сообщений до отправки в модель. Схемы инструментов
остаются, поэтому формат вызова не теряется.
"""
import hashlib
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"

FUNC = '''

DEMO_ANCHOR = "Check if port 80 is open on 10.0.0.1"


def _strip_demo_example(msgs):
    """Удаляет встроенный образец вызова инструмента из истории запроса."""
    drop = set()
    n = len(msgs)
    for i, m in enumerate(msgs):
        if not isinstance(m, dict) or m.get("role") != "user":
            continue
        if DEMO_ANCHOR not in _text_of(m.get("content")):
            continue
        drop.add(i)
        j = i + 1
        while j < n and isinstance(msgs[j], dict) and msgs[j].get("role") in ("assistant", "tool"):
            drop.add(j)
            if msgs[j].get("role") == "assistant" and not msgs[j].get("tool_calls"):
                break
            j += 1
    if not drop:
        return 0
    for i in sorted(drop, reverse=True):
        del msgs[i]
    return len(drop)

'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if "_strip_demo_example" in src:
        print("уже пропатчен")
        return 0
    anchor = "def _dbg_shape(data):"
    if anchor not in src:
        print("НЕТ anchor _dbg_shape")
        return 1
    src = src.replace(anchor, FUNC.strip("\n") + "\n\n\n" + anchor, 1)

    old = '''                    _dbg_shape(data)
                    prime_fuse_from_transcript(data)'''
    new = '''                    _dbg_shape(data)
                    _n_demo = _strip_demo_example(data.get("messages") or [])
                    if _n_demo:
                        _policy_log("demo_stripped", "messages=%d" % _n_demo)
                    prime_fuse_from_transcript(data)'''
    if old not in src:
        print("НЕТ места вызова")
        return 1
    src = src.replace(old, new, 1)

    bak = SRC + ".bak-demo-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
