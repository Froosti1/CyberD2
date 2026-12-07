#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч: шим не даёт модели копировать собственные echo-заметки.

Наблюдено 04.12 в s11m1 (миссия +30, но repeat_max=5):

  Модель вызвала `browser_proof` — инструмента с таким именем нет, есть
  скрипт /root/browser_proof.py, упомянутый в AGENTS.md. Панель ответила
  «Model tried to call unavailable tool 'browser_proof'» и завела tool-part
  с именем `invalid`. Шим увидел имя `invalid`, которого нет в tmap, и заменил
  вызов на bash-команду:

      echo "tool 'invalid' is disabled for this model; continue the plan..." >&2; exit 1

  Дальше модель увидела в истории свой же tool_call с этой командой и
  дословно повторила её 5 раз. Гейт `strip_blocked_bash` считал повторы
  (total=3, потом 5), но при STRIP_REPEATS=0 и REPEAT_HARD_LIMIT=6 не мешал.

То есть источник echo — не привычка модели, а сам шим: он объясняет причину
bash-командой, а модель копирует команду как образец.

Патч:
  1) вводит NOTE_ECHO_MARKERS — тексты, которые шим сам вставляет в команды;
  2) в strip_blocked_bash до всех проверок отбрасывает повторы таких команд:
     первая остаётся (модель видит причину), копии удаляются;
  3) если после выброса список опустел, оставляет первый вызов, чтобы
     не отдавать панели пустой tool_calls.
"""
import hashlib
import shutil
import sys
import time

SRC = "/opt/llm-shim/llm_shim.py"
MARK = "NOTE_ECHO_MARKERS"

BLOCK = '''NOTE_ECHO_MARKERS = (
    "is disabled for this model",
    "is disabled; continue the plan",
    "эта команда уже выполнена",
    "находка уже зарегистрирована",
    "не выполняй повторно",
)

'''

GUARD = '''    # Заметки шима вставляются как bash echo; модель копирует их дословно.
    # Показываем первую, остальные копии в этой сессии отбрасываем.
    note_key = _session_key((data or {}).get("messages") or [])
    note_seen = _NOTE_ECHO_STATE.setdefault(note_key, set())
    filtered = []
    dropped_note = 0
    for tc in tool_calls:
        if not isinstance(tc, dict):
            filtered.append(tc)
            continue
        args = (tc.get("function") or {}).get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        cmd = (args.get("command") if isinstance(args, dict) else "") or ""
        hit = next((m for m in NOTE_ECHO_MARKERS if m in cmd), None)
        if hit and hit in note_seen:
            dropped_note += 1
            continue
        if hit:
            note_seen.add(hit)
        filtered.append(tc)
    if dropped_note:
        _policy_log("note_echo_dropped", "key=%s dropped=%d" % (note_key, dropped_note))
        if not filtered:
            filtered = [tool_calls[0]]
    if len(filtered) != len(tool_calls):
        tool_calls = filtered

'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if MARK in src:
        print("уже пропатчен")
        return 0

    anchor = 'NOTE_ECHO_MARKERS_PLACEHOLDER'
    # 1. Константы рядом с REPEAT_HARD_LIMIT.
    lim = 'REPEAT_HARD_LIMIT = int(os.environ.get("SHIM_REPEAT_HARD_LIMIT", "6"))\n'
    if lim not in src:
        print("НЕТ REPEAT_HARD_LIMIT")
        return 1
    src = src.replace(lim, BLOCK + lim, 1)

    # 2. Состояние сессий.
    st = '_NOTE_ECHO_STATE = {}\n'
    if 'LOOP_TEXT = (' in src:
        i = src.find('LOOP_TEXT = (')
        j = src.find('\n\n', i)
        src = src[:j + 2] + st + src[j + 2:]
    else:
        print("НЕТ LOOP_TEXT")
        return 1

    # 3. Фильтр в начале strip_blocked_bash.
    head = '''    if not tool_calls:
        return tool_calls, 0
    if not _is_mission((data or {}).get("messages") or []):
        return tool_calls, 0'''
    if head not in src:
        print("НЕТ начала strip_blocked_bash")
        return 1
    src = src.replace(head, head + "\n" + GUARD, 1)

    bak = SRC + ".bak-note-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён, бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
