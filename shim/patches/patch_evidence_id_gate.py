#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Гейт: выдуманные evidence_request_ids не проходят в регистрацию.

Наблюдено 04.12 в s11m3 (шим уже с патчем note-echo):
  модель сделала baseline и exploit, но пропустила evid.sh и вызвала
  report_vulnerability с id `req_5d4b6a9f7eb2ezWjJhZqHn8lK`, которого
  инструмент не выдавал. Регистрация прошла с несуществующей уликой.

Почему существующие хуки не поймали:
  * `enforce_ingest` срабатывает только если в контексте есть строка вида
    `evidence_ingest.py ses_...` (INGEST_RE) и оба URL (BASE_URL_RE/EXP_URL_RE).
    В s11m3 модель evid.sh не вызывала — совпадений нет, хук вышел.
  * `repair_report_args` подставляет id из `_last_ids(text)`, но ищет в общем
    тексте контекста и только после маркера `"ids"`; выдуманный id модель
    пишет сама, и он в контекст на момент хука ещё не попадает.

Что делает гейт:
  настоящее id — только то, что инструмент напечатал в tool-результате
  (evid.sh печатает `{"ids": ["req_..."]}`). Проверка идёт по сообщениям
  role=tool/function, а не по всему тексту, поэтому собственная выдумка
  модели не может подтвердить сама себя.

Поведение:
  * все id настоящие            -> вызов не меняется;
  * часть настоящие             -> остаются только настоящие;
  * ни одного настоящего, но
    результаты инструментов есть -> вместо регистрации выполняется
    `python3 /root/evidence_ids.py`: печатает реальные id этой сессии
    или сообщает, что улик нет и сначала нужен evid.sh;
  * результатов инструментов
    в контексте нет вовсе        -> гейт не судит (нечем проверить).

Тест на копии: python3 patch_evidence_id_gate.py --src /tmp/llm_shim_copy.py
"""
import hashlib
import os
import shutil
import sys
import time

SRC = os.environ.get("SHIM_SRC", "/opt/llm-shim/llm_shim.py")
MARK = "gate_evidence_ids"

GATE = '''EVIDENCE_ROLES = ("tool", "function")


def _real_req_ids(msgs):
    """req_ id, реально напечатанные инструментом (role=tool), не моделью."""
    ids = set()
    for m in msgs or []:
        if not isinstance(m, dict) or m.get("role") not in EVIDENCE_ROLES:
            continue
        text = _tool_text(m.get("content")) or ""
        for t in ID_RE.findall(text):
            ids.add(t)
    return ids


def _has_tool_msgs(msgs):
    for m in msgs or []:
        if isinstance(m, dict) and m.get("role") in EVIDENCE_ROLES:
            return True
    return False


def gate_evidence_ids(tool_calls, data):
    """Отбрасывает выдуманные evidence_request_ids.

    Настоящие id — только напечатанные инструментом в tool-результате.
    Если регистрация ссылается на id, которого инструмент не выдавал,
    вызов не пропускается: модель отправляется посмотреть реальные id.
    """
    if not tool_calls:
        return tool_calls
    msgs = (data or {}).get("messages") or []
    real = _real_req_ids(msgs)
    if not real and not _has_tool_msgs(msgs):
        return tool_calls
    for tc in tool_calls:
        if not isinstance(tc, dict):
            continue
        fn = tc.get("function") or {}
        if fn.get("name") != "report_vulnerability":
            continue
        raw = fn.get("arguments")
        if isinstance(raw, str):
            try:
                d = json.loads(raw)
            except Exception:
                continue
        elif isinstance(raw, dict):
            d = dict(raw)
        else:
            continue
        if not isinstance(d, dict):
            continue
        ids = d.get("evidence_request_ids")
        if not ids:
            continue
        if isinstance(ids, str):
            ids = [ids]
        ids = [str(i) for i in ids if isinstance(i, (str, int))]
        good = [i for i in ids if i in real]
        bad = [i for i in ids if i not in real]
        if not bad:
            continue
        if good:
            d["evidence_request_ids"] = good
            fn["arguments"] = json.dumps(d, ensure_ascii=False)
            _policy_log("evidence_id_gate",
                        "trimmed=%d kept=%d" % (len(bad), len(good)))
            continue
        fn["name"] = "bash"
        fn["arguments"] = json.dumps(
            {"command": "python3 /root/evidence_ids.py",
             "description": "Проверка реальных evidence id перед регистрацией"},
            ensure_ascii=False)
        _policy_log("evidence_id_gate",
                    "blocked=%s real=%d" % (",".join(bad)[:80], len(real)))
    return tool_calls


'''

ANCHOR = '''    Выброс вызовов выключен по умолчанию (SHIM_STRIP_REPEATS=1 включает).
    """
    if not tool_calls:
        return tool_calls, 0'''

NEW = '''    Выброс вызовов выключен по умолчанию (SHIM_STRIP_REPEATS=1 включает).
    """
    tool_calls = gate_evidence_ids(tool_calls, data)
    if not tool_calls:
        return tool_calls, 0'''

DEF = "def strip_blocked_bash(tool_calls, data):"


def main():
    src = open(SRC, encoding="utf-8").read()
    if MARK in src:
        print("уже пропатчен:", SRC)
        return 0
    if DEF not in src:
        print("НЕ НАЙДЕНА функция strip_blocked_bash")
        return 1
    if ANCHOR not in src:
        print("НЕ НАЙДЕН якорь внутри strip_blocked_bash")
        return 1
    src = src.replace(DEF, GATE + DEF, 1)
    src = src.replace(ANCHOR, NEW, 1)
    bak = SRC + ".bak-idgate-%s" % time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SRC, bak)
    open(SRC, "w", encoding="utf-8").write(src)
    print("патч применён:", SRC)
    print("бэкап:", bak)
    print("sha256:", hashlib.sha256(src.encode()).hexdigest()[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
