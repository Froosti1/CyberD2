#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч 10a: прекратить бесконечный цикл одной команды, не подменяя финал.

Наблюдено 03.12 в серии s10 (миссия s10m1):
  модель выполнила `/root/payload_lab.py list --context html_attr_double`
  **42 раза** подряд. Гейт `dedupe_gate` срабатывал (в логе n=3…35), но
  только считал: выброс вызовов отключён (`SHIM_STRIP_REPEATS=0`, патч 8d),
  потому что старый выброс подменял ответ ложным «находка уже зарегистрирована».

  Итог: миссия сожгла 6 минут на цикл, находку не зарегистрировала, repeat_max=42.

Что делает патч:
  * вводит `REPEAT_HARD_LIMIT` (по умолчанию 6): одна и та же команда в одной
    сессии больше не проходит;
  * срабатывает только когда счётчик по сессии дошёл до лимита — то есть
    блокировка локальна и не переносится на другие миссии;
  * вместо ложного финала подставляет короткий правдивый текст:
    «Шаг повторён N раз, команда заблокирована. Следующий шаг — другая команда.»
  * `STRIP_REPEATS` остаётся выключенным: выброс по глобальному счётчику
    (прежнее поведение) НЕ включается.

То есть это узкая заплатка на цикл, а не возврат к прежней подмене.
"""
import hashlib
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
MARK = "REPEAT_HARD_LIMIT"

BLOCK = '''REPEAT_HARD_LIMIT = int(os.environ.get("SHIM_REPEAT_HARD_LIMIT", "6"))
LOOP_TEXT = ("Шаг повторён слишком много раз, команда заблокирована в этой сессии. "
             "Следующий шаг — другая команда.")

'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if MARK in src:
        print("уже пропатчен")
        return 0

    anchor = "STRIP_REPEATS = os.environ.get(\"SHIM_STRIP_REPEATS\", \"0\") == \"1\"\n"
    if anchor not in src:
        print("НЕТ anchor STRIP_REPEATS")
        return 1
    src = src.replace(anchor, anchor + BLOCK, 1)

    # Вставляем проверку жёсткого лимита в strip_blocked_bash перед возвратом
    # при выключенном STRIP_REPEATS.
    old = '''    if not STRIP_REPEATS:
        return tool_calls, 0
    if not blocked:
        return tool_calls, 0'''
    new = '''    if not STRIP_REPEATS:
        # Жёсткий лимит на цикл одной команды: блокируем только её, только
        # в этой сессии, и говорим правду вместо выдуманного финала.
        hard = set()
        for cmd in own:
            gk = key + "\\x00" + cmd
            if _GLOBAL_COUNTS.get(gk, 0) >= REPEAT_HARD_LIMIT:
                hard.add(cmd)
        if not hard:
            return tool_calls, 0
        kept = []
        removed = 0
        for tc in tool_calls:
            if not isinstance(tc, dict):
                kept.append(tc)
                continue
            fn = (tc.get("function") or {}).get("name")
            args = (tc.get("function") or {}).get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {}
            cmd = _norm_cmd(args.get("command") if isinstance(args, dict) else "")
            if fn == "bash" and cmd in hard:
                removed += 1
            else:
                kept.append(tc)
        if removed:
            _policy_log("repeat_hard_limit",
                        "key=%s removed=%d" % (key, removed))
        return kept, removed
    if not blocked:
        return tool_calls, 0'''
    if old not in src:
        print("НЕТ блока возврата strip_blocked_bash")
        return 1
    src = src.replace(old, new, 1)

    # Текст подстановки при выбросе: без утверждения о регистрации находки.
    old_stop = 'STOP_TEXT = ("Шаг не выполнен: команда повторена слишком часто. "\n             "Продолжаю другим шагом; находка не регистрировалась.")'
    new_stop = 'STOP_TEXT = LOOP_TEXT'
    if old_stop in src:
        src = src.replace(old_stop, new_stop, 1)

    bak = SRC + ".bak-loop-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
