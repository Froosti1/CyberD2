#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч шима: пустой ход после снятия вызова инструмента.

Наблюдение (t5/t6, DVWA medium, v50): 192 и 327 сообщений ассистента без
текста и без вызовов инструментов, по 2 секунды на шаг, 0 собственных
команд. В логе шима на каждый такой шаг приходили строки
`POLICY repeat_hard_limit key=... removed=1`, то есть вызов bash снимался
как повтор, а при SHIM_STRIP_REPEATS=0 текст-заглушка не подставлялась.
Панель получала пустое сообщение, повторяла тот же контекст, модель
повторяла ту же команду — замкнутый цикл до таймаута миссии.

Патч:
  1. запоминает снятую команду (`_REPEAT_LAST`);
  2. на снятом повторе отдаёт непустой текст с требованием сменить шаг;
  3. на любом другом вызове, выброшенном гейтами, тоже отдаёт текст;
  4. запрещает синтез вызова инструмента на таком ходе (`_no_synth`),
     чтобы заглушка не превращалась в принудительный отчёт;
  5. пишет в журнал `EMPTY_TURN_FIX kind=...`, чтобы дефект был виден в аудите.
"""
import os
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"

REPEAT_TEXT = (
    "Шим остановил повтор: эта команда уже выполнялась максимальное число раз "
    "и снята с выполнения. Не отправляй её снова. Возьми модуль DVWA, который "
    "ещё не проверялся, и построй запрос иначе — другой endpoint, параметр или "
    "payload. Подтверждённое регистрируй через report_vulnerability."
)

GATE_TEXT = (
    "Шим отклонил этот вызов: он не прошёл гейт безопасности (область, улика "
    "или формат аргументов). Не повторяй его. Смени шаг: другой модуль DVWA, "
    "другой endpoint или корректный report_vulnerability с id из вывода "
    "evidence_ingest.py."
)

HELPER = '''

REPEAT_STOP_TEXT = {repeat!r}

GATE_STOP_TEXT = {gate!r}


def repeat_stop_text(data, n=0):
    """Непустой текст для хода, у которого сняли повторную команду."""
    try:
        key = _session_key((data or {{}}).get("messages") or [])
    except Exception:
        key = ""
    cmd = (_REPEAT_LAST.get(key) or "").strip()
    if cmd:
        return REPEAT_STOP_TEXT + " Повторённая команда: " + cmd[:160]
    return REPEAT_STOP_TEXT


def gate_stop_text(data, n=0):
    """Непустой текст для хода, у которого гейт выбросил вызов."""
    return GATE_STOP_TEXT


def _empty_fix(kind):
    try:
        with open("/var/log/llm-tools.log", "a", encoding="utf-8") as f:
            f.write("EMPTY_TURN_FIX kind=%s" % kind + chr(10))
    except Exception:
        pass

'''.format(repeat=REPEAT_TEXT, gate=GATE_TEXT)

EDITS = [
    # 1. состояние: последняя снятая команда
    ("REPEAT_LIMIT = 2\n",
     "REPEAT_LIMIT = 2\n_REPEAT_LAST = {}\n", 1),
    # 2. запомнить снятую команду
    ('            if fn == "bash" and cmd in hard:\n                removed += 1\n',
     '            if fn == "bash" and cmd in hard:\n'
     '                removed += 1\n'
     '                _REPEAT_LAST[key] = cmd\n', 1),
    # 3. тексты-заглушки
    ("STOP_TEXT = (", HELPER.lstrip("\n") + "\nSTOP_TEXT = (", 1),
    # 4. инициализация флага хода
    ("        self._tc_seen = False\n",
     "        self._tc_seen = False\n        self._no_synth = False\n", 1),
    # 5. счётчик входа в гейты
    ("                                _hook_err = \"\"\n",
     "                                _n_in = len(_list)\n                                _hook_err = \"\"\n", 1),
    # 6. ветки «непустой ход»
    ('''                                elif STRIP_REPEATS and (_strip_on() or _dedup_n):
                                    if not (_d.get("content") or "").strip():
                                        _d["content"] = STOP_TEXT
                                        _ch["delta"] = _d
                                    _ch["finish_reason"] = "stop"
''',
     '''                                elif STRIP_REPEATS and (_strip_on() or _dedup_n):
                                    if not (_d.get("content") or "").strip():
                                        _d["content"] = STOP_TEXT
                                        _ch["delta"] = _d
                                    _ch["finish_reason"] = "stop"
                                elif _dedup_n:
                                    # Пустой ход замыкает цикл: панель повторяет
                                    # тот же контекст, модель — ту же команду.
                                    _d["content"] = repeat_stop_text(data, _dedup_n)
                                    _ch["delta"] = _d
                                    _ch["finish_reason"] = "stop"
                                    self._no_synth = True
                                    _empty_fix("repeat")
                                elif _n_in and not (_d.get("content") or "").strip():
                                    _d["content"] = gate_stop_text(data, _n_in)
                                    _ch["delta"] = _d
                                    _ch["finish_reason"] = "stop"
                                    self._no_synth = True
                                    _empty_fix("gate")
''', 1),
    # 7. не синтезировать вызов на заглушке
    ('                            if _ch.get("finish_reason") and not self._tc_seen:\n',
     '                            if (_ch.get("finish_reason") and not self._tc_seen\n'
     '                                    and not self._no_synth):\n', 1),
]


def main():
    src = open(PATH, encoding="utf-8").read()
    problems = []
    for find, repl, expect in EDITS:
        n = src.count(find)
        if n != expect:
            problems.append("anchor %r: найдено %d, ожидалось %d" % (find[:60], n, expect))
    if problems:
        print("ПАТЧ НЕ ПРИМЕНЁН:")
        for p in problems:
            print(" -", p)
        return 2
    if "--check" in sys.argv:
        print("ЯКОРЯ_OK edits=%d" % len(EDITS))
        return 0
    backup = PATH + ".bak-emptyturn-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(PATH, backup)
    out = src
    for find, repl, expect in EDITS:
        out = out.replace(find, repl, expect)
    open(PATH, "w", encoding="utf-8").write(out)
    compile(out, PATH, "exec")
    print("ПАТЧ_ПРИМЕНЁН backup=%s" % os.path.basename(backup))
    return 0


if __name__ == "__main__":
    sys.exit(main())
