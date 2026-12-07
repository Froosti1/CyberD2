#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Подмены шима: машинный маркер вместо русского echo-текста.

Проблема (наблюдено 03–04.12):
  когда шим блокировал повторную регистрацию или необъявленный инструмент, он
  подставлял bash-команду вида

      echo 'находка уже зарегистрирована; повторная запись отменена' >&2; exit 1

  Модель видела в истории собственный tool_call с этой командой и копировала её
  как образец «как сообщают результат». В базе 283 исполнения одного такого
  echo и 185 другого — 468 раз прибор сам показал модели пример, который потом
  же и запрещал в промпте.

Что делает патч:
  1) вводит `_guard_cmd(code, arg)` — команда печатает машинный токен
     `SHIM_GUARD=<CODE>[:arg]` и выходит с кодом 1. Пересказывать нечего.
  2) заменяет пять echo-подстановок: repeat guard, fuse, две ветки
     «инструмент не объявлен», блокировку дубликата регистрации.
  3) `rewrite_duplicate_results` вместо русского абзаца с указанием
     «останови регистрацию и выдай отчёт» пишет JSON-маркер.
  4) добавляет `SHIM_GUARD=` в NOTE_ECHO_MARKERS, чтобы повторы маркера
     отбрасывались так же, как раньше отбрасывались повторы echo.
  5) имя инструмента санитизируется: раньше оно вставлялось в `echo "..."`
     без экранирования, и модель могла подсунуть кавычки или `;`.

Запуск:
  python3 patch_guard_markers.py --src /tmp/copy.py   # проверка на копии
  python3 patch_guard_markers.py                      # боевой шим
"""
import argparse
import hashlib
import os
import shutil
import sys
import time

DEFAULT = "/opt/llm-shim/llm_shim.py"
MARK = "SHIM_GUARD="

HELPERS = '''GUARD_MARK = "SHIM_GUARD="


def _guard_name(name):
    """Безопасное имя инструмента: приходит от модели, может содержать что угодно."""
    s = re.sub(r"[^A-Za-z0-9_.-]", "", str(name or ""))[:40]
    return s or "unknown"


def _guard_cmd(code, arg=None):
    """bash-команда-маркер для блокировок шима.

    Печатает машинный токен, а не русский текст: раньше здесь стоял
    `echo '<фраза>'`, и модель копировала эту команду как образец отчёта.
    """
    if arg is None:
        return "printf 'SHIM_GUARD=%s\\\\n' >&2; exit 1" % code
    return ("printf 'SHIM_GUARD=%s:%%s\\\\n' '%s' >&2; exit 1"
            % (code, _guard_name(arg)))


'''

PAIRS = [
    # 1. repeat guard
    (r'''                    fn["arguments"] = json.dumps(
                        {"command": "echo 'эта команда уже выполнена "
                                    + str(_n) + " раз с тем же результатом; "
                                    "измени URL/аргумент или инструмент, либо переходи к выводу' >&2; exit 1",
                         "description": "repeat guard: команда повторяется"}, ensure_ascii=False)''',
     r'''                    fn["arguments"] = json.dumps(
                        {"command": _guard_cmd("REPEAT", _n),
                         "description": "shim:repeat"}, ensure_ascii=False)'''),

    # 2. fuse (уже регистрировали в этой сессии)
    (r'''                fn["arguments"] = json.dumps(
                    {"command": "echo 'находка уже зарегистрирована в этой сессии; повторная запись не выполняется' >&2; exit 1",
                     "description": "fuse: повторная регистрация заблокирована"},
                    ensure_ascii=False)''',
     r'''                fn["arguments"] = json.dumps(
                    {"command": _guard_cmd("REPORT_FUSE"),
                     "description": "shim:report_fuse"},
                    ensure_ascii=False)'''),

    # 3. инструмент вне списка рассылки (task/skill/…)
    (r'''            note = ("tool '" + str(name) + "' is disabled; continue the plan with "
                    "bash and report_vulnerability only")
            fn["name"] = "bash"
            fn["arguments"] = json.dumps(
                {"command": "echo \"" + note + "\" >&2; exit 1",
                 "description": "disabled tool notice"}, ensure_ascii=False)
            continue''',
     r'''            fn["name"] = "bash"
            fn["arguments"] = json.dumps(
                {"command": _guard_cmd("TOOL_NOT_ADVERTISED", name),
                 "description": "shim:tool_not_advertised"}, ensure_ascii=False)
            continue'''),

    # 4. инструмент не объявлен моделью (tmap miss)
    (r'''                note = ("tool '" + str(name) + "' is disabled for this model; "
                        "continue the plan with bash and report_vulnerability only")
                fn["name"] = "bash"
                fn["arguments"] = json.dumps(
                    {"command": "echo \"" + note + "\" >&2; exit 1",
                     "description": "disabled tool notice"}, ensure_ascii=False)''',
     r'''                fn["name"] = "bash"
                fn["arguments"] = json.dumps(
                    {"command": _guard_cmd("TOOL_NOT_ADVERTISED", name),
                     "description": "shim:tool_not_advertised"}, ensure_ascii=False)'''),

    # 5. дубликат регистрации
    (r'''            fn["arguments"] = json.dumps({
                "command": "echo 'находка уже зарегистрирована; повторная запись отменена' >&2; exit 1",
                "description": "duplicate registration blocked"}, ensure_ascii=False)''',
     r'''            fn["arguments"] = json.dumps({
                "command": _guard_cmd("REPORT_DUPLICATE"),
                "description": "shim:report_duplicate"}, ensure_ascii=False)'''),

    # 6. перезапись tool-результата про duplicate registration
    (r'''            m["content"] = ("Находка уже зарегистрирована в этой сессии. Повторная "
                            "регистрация не требуется и будет отклонена. "
                            "Останови регистрацию и выдай итоговый отчёт.")''',
     r'''            m["content"] = json.dumps(
                {"shim": "duplicate_report",
                 "status": "already_registered",
                 "action": "stop_registration"}, ensure_ascii=False)'''),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=DEFAULT)
    a = ap.parse_args()
    src = open(a.src, encoding="utf-8").read()

    if "def _guard_cmd(" in src:
        print("уже пропатчен:", a.src)
        return 0

    # helper до первого использования (NOTE_ECHO_MARKERS ссылается на GUARD_MARK)
    anchor = 'DEDUPE_MARK = "[[DEDUPE-GATE]]"'
    if anchor not in src:
        print("НЕ НАЙДЕН anchor DEDUPE_MARK")
        return 1
    src = src.replace(anchor, HELPERS + anchor, 1)

    # маркер в NOTE_ECHO_MARKERS
    note_old = 'NOTE_ECHO_MARKERS = (\n    "is disabled for this model",'
    note_new = 'NOTE_ECHO_MARKERS = (\n    GUARD_MARK,\n    "is disabled for this model",'
    if note_old not in src:
        print("НЕ НАЙДЕН NOTE_ECHO_MARKERS")
        return 1
    src = src.replace(note_old, note_new, 1)

    # пять подстановок + перезапись результата
    for i, (old, new) in enumerate(PAIRS, 1):
        n = src.count(old)
        if n != 1:
            print("САЙТ %d: найдено %d совпадений, ожидалось 1 — патч отменён" % (i, n))
            return 1
        src = src.replace(old, new, 1)

    # проверка: в подстановках не осталось echo
    for bad in ('"command": "echo', "echo 'находка", "echo \\\""):
        if bad in src:
            print("ВНИМАНИЕ: остался фрагмент", bad)

    bak = a.src + ".bak-guard-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(a.src, bak)
    open(a.src, "w", encoding="utf-8").write(src)
    print("патч применён:", a.src)
    print("бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
