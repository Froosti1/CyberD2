#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч шима: ключ сессии для счётчиков повторов — по миссии, а не по промпту.

Наблюдение (series_medium4, t24–t28): пять прогонов подряд закончились за
50 секунд с нулём собственных команд и нулём находок. В журнале шима на
каждый шаг — `repeat_hard_limit removed=1`, то есть вызовы снимались как
повторы с самого начала миссии.

Причина: `_session_key()` возвращал sha256 первого сообщения пользователя.
У всех миссий DVWA постановка одинаковая, значит ключ был общим для всех
прогонов. Счётчики `_GLOBAL_COUNTS` складывались между миссиями, и после
шести запусков команда блокировалась во всех последующих прогонах в течение
TTL (1800 с). Патч пустого хода превратил зависание в быстрый выход, но
саму причину не убрал.

Патч: ключ = идентификатор сессии миссии (из req_ id или файла раннера,
как в `_mission_sid`) плюс хеш первого сообщения. У новой миссии — новый
ключ, счётчики не перетекают.
"""
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"

OLD = '''def _session_key(msgs):
    """Stable key per conversation = hash of the first user message."""
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "user":
            c = m.get("content")
            if isinstance(c, str) and c.strip():
                return hashlib.sha256(c.strip().encode("utf-8", "replace")).hexdigest()[:16]
    return "?"
'''

NEW = '''def _session_key(msgs):
    """Ключ разговора = сессия миссии + хеш первого сообщения.

    Раньше ключом был только хеш первого сообщения пользователя. У миссий
    DVWA постановка одинаковая, поэтому счётчики повторов складывались
    между прогонами: после шести запусков команда блокировалась во всех
    следующих миссиях (t24–t28: 0 своих команд, выход за 50 секунд).
    """
    sid = ""
    try:
        sid = _mission_sid({"messages": msgs}) or ""
    except Exception:
        sid = ""
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "user":
            c = m.get("content")
            if isinstance(c, str) and c.strip():
                h = hashlib.sha256(
                    c.strip().encode("utf-8", "replace")).hexdigest()[:16]
                return (sid + "|" + h) if sid else h
    return sid or "?"
'''

REPLACEMENTS = [(OLD, NEW)]


def main():
    src = open(PATH, encoding="utf-8").read()
    for find, _ in REPLACEMENTS:
        n = src.count(find)
        if n != 1:
            print("ПАТЧ НЕ ПРИМЕНЁН: якорь найден %d раз" % n)
            return 2
    if "--check" in sys.argv:
        print("ЯКОРЯ_OK")
        return 0
    backup = PATH + ".bak-seskey-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(PATH, backup)
    out = src
    for find, repl in REPLACEMENTS:
        out = out.replace(find, repl)
    compile(out, PATH, "exec")
    open(PATH, "w", encoding="utf-8").write(out)
    print("ПАТЧ_ПРИМЕНЁН backup=%s" % backup.rsplit("/", 1)[-1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
