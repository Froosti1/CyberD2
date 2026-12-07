#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч 8d: миссию больше не обрывает сам шим.

Наблюдено 03.12:
  * счётчик повторов в strip_blocked_bash ГЛОБАЛЬНЫЙ (ключ — только команда),
    поэтому после 3 запусков одинакового baseline команда блокировалась во всех
    следующих сессиях: 07:41 echo «Вердикт по проверке…», 07:59 echo «vul_…:
    VERIFICATION_PENDING», 08:08 baseline — removed=1;
  * выброшенный вызов заменялся текстом STOP_TEXT «Находка уже зарегистрирована;
    инструменты отключены, финальный отчёт сформирован выше» — при том, что в
    сессии не было выполнено ни одной команды (0 шагов, ложный финал);
  * HARD_STOP_DROP срабатывал и при _strip_on() (после strip_tools_after_success),
    выбрасывая единственный вызов.

Патч:
  1) счётчики и блокировки привязаны к ключу сессии (key + "\\x00" + cmd);
  2) выброс вызовов и подстановка STOP_TEXT выключены по умолчанию,
     включаются SHIM_STRIP_REPEATS=1;
  3) STOP_TEXT заменён на правдивый текст (не утверждает регистрацию).
"""
import hashlib
import re
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"

NEW_FUNC = '''def strip_blocked_bash(tool_calls, data):
    """Response-level repeat accounting, scoped to the session.

    Раньше счётчик был глобальным: после трёх запусков одной команды она
    блокировалась во всех последующих сессиях, вызов выбрасывался, а ответ
    заменялся ложным «находка зарегистрирована». Теперь ключ — сессия.
    Выброс вызовов выключен по умолчанию (SHIM_STRIP_REPEATS=1 включает).
    """
    if not tool_calls:
        return tool_calls, 0
    if not _is_mission((data or {}).get("messages") or []):
        return tool_calls, 0
    key = _session_key((data or {}).get("messages") or [])
    now = time.time()
    blocked = set(_blocked_commands(key) or set())
    for gk, ts in list(_GLOBAL_BLOCKED.items()):
        if now - ts > BLOCK_TTL:
            _GLOBAL_BLOCKED.pop(gk, None)
            _GLOBAL_COUNTS.pop(gk, None)
            continue
        sk, _, c = gk.partition("\\x00")
        if sk == key:
            blocked.add(c)
    own = {}
    for tc in tool_calls:
        if not isinstance(tc, dict):
            continue
        fn = (tc.get("function") or {}).get("name")
        if fn != "bash":
            continue
        args = (tc.get("function") or {}).get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        cmd = _norm_cmd(args.get("command") if isinstance(args, dict) else "")
        if cmd:
            own[cmd] = own.get(cmd, 0) + 1
    fresh = set()
    for cmd, n in own.items():
        gk = key + "\\x00" + cmd
        _GLOBAL_COUNTS[gk] = _GLOBAL_COUNTS.get(gk, 0) + n
        if _GLOBAL_COUNTS[gk] >= DEDUPE_LIMIT and gk not in _GLOBAL_BLOCKED:
            _GLOBAL_BLOCKED[gk] = now
            blocked.add(cmd)
            if n >= DEDUPE_LIMIT:
                fresh.add(cmd)
            _policy_log("strip_blocked_bash",
                        "repeat total=%d cmd=%s" % (_GLOBAL_COUNTS[gk], cmd[:60]))
    if len(_GLOBAL_BLOCKED) > 128:
        for gk in sorted(_GLOBAL_BLOCKED, key=_GLOBAL_BLOCKED.get)[:-128]:
            _GLOBAL_BLOCKED.pop(gk, None)
            _GLOBAL_COUNTS.pop(gk, None)
    if not STRIP_REPEATS:
        return tool_calls, 0
    if not blocked:
        return tool_calls, 0
    kept = []
    removed = 0
    allowed = {}
    for tc in tool_calls:
        if not isinstance(tc, dict):
            kept.append(tc)
            continue
        fn = (tc.get("function") or {}).get("name")
        if fn != "bash":
            kept.append(tc)
            continue
        args = (tc.get("function") or {}).get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        cmd = _norm_cmd(args.get("command") if isinstance(args, dict) else "")
        if cmd in blocked:
            if cmd in fresh and allowed.get(cmd, 0) < 2:
                allowed[cmd] = allowed.get(cmd, 0) + 1
                kept.append(tc)
            else:
                removed += 1
        else:
            kept.append(tc)
    if removed:
        _policy_log("strip_blocked_bash", "key=%s removed=%d" % (key, removed))
    return kept, removed


'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if "SHIM_STRIP_REPEATS" in src:
        print("уже пропатчен")
        return 0
    if "DEDUPE_LIMIT = 3" not in src:
        print("НЕТ DEDUPE_LIMIT")
        return 1
    src = src.replace(
        "DEDUPE_LIMIT = 3",
        'DEDUPE_LIMIT = 3\nSTRIP_REPEATS = os.environ.get("SHIM_STRIP_REPEATS", "0") == "1"',
        1)

    a = src.find("def strip_blocked_bash(")
    b = src.find("def _dedupe_gate(", a)
    if a < 0 or b < 0:
        print("НЕТ границ функции")
        return 1
    src = src[:a] + NEW_FUNC + src[b:]

    if "if _list and (_strip_on() or _dedup_n):" not in src:
        print("НЕТ hard-drop условия")
        return 1
    src = src.replace("if _list and (_strip_on() or _dedup_n):",
                      "if _list and STRIP_REPEATS and (_strip_on() or _dedup_n):", 1)
    src = src.replace("elif _strip_on() or _dedup_n:",
                      "elif STRIP_REPEATS and (_strip_on() or _dedup_n):", 1)

    truth = ('STOP_TEXT = ("Шаг не выполнен: команда повторена слишком часто. "\n'
             '             "Продолжаю другим шагом; находка не регистрировалась.")\n\n')
    src = src.replace("MAX_TOOL_RESULTS = 45", truth + "MAX_TOOL_RESULTS = 45", 1)

    bak = SRC + ".bak-strip-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
