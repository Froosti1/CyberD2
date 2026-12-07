#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Дедуп на уровне данных: одна строка на (session, endpoint).

Почему не гейт на вызове. Первая версия заменяла повторный
report_vulnerability на SHIM_GUARD=DUPLICATE_ENDPOINT. Модель воспринимала
это как отказ и повторяла тот же отчёт: t65 — семь кругов на brute, t66 —
13 шагов без собственных команд. Гейт на вызове борется с симптомом и ломает
поведение.

Правильное место — таблица находок. Отчёт модели проходит как обычно (ничего
не блокируется, модель не видит «ошибки»), а на завершении хода остаётся
ровно одна строка на (session_id, endpoint без хвостового слэша). Приоритет:
отчёт модели (описание без «Подтверждено уликой»), затем самая ранняя строка.

Что делает патч:
  1. gate_endpoint_dedupe становится no-op (вызовы в SSE/NDJSON/нестриме
     остаются, чтобы не переписывать точки подключения);
  2. добавляется _dedupe_endpoint_rows(sid);
  3. turn_end_hook вызывает её после _dedupe_shim_rows.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()

if "_dedupe_endpoint_rows" in src:
    print("уже пропатчено")
    sys.exit(0)

start = src.find("def _dedupe_rewrite(tc, key, why):")
end = src.find("def gate_severity_reference(tc_list, data):")
if start < 0 or end <= start:
    print("НЕ НАЙДЕНЫ границы дедуп-гейта", file=sys.stderr)
    sys.exit(2)

NEW = '''def gate_endpoint_dedupe(tc_list, data):
    """Оставлено для совместимости точек подключения: дубли чистит база.

    Дедуп перенесён на уровень данных (_dedupe_endpoint_rows): блокировка
    вызова выглядела для модели как отказ и вызывала петли (t65, t66).
    """
    return 0


def _dedupe_endpoint_rows(sid):
    """Оставляет одну находку на (session, endpoint без хвостового слэша).

    Приоритет — отчёт модели (описание без пометки «Подтверждено уликой»),
    затем более ранняя позиция. Возвращает число удалённых строк.
    """
    try:
        con = sqlite3.connect(SHIM_DB, timeout=5)
    except Exception:  # noqa: BLE001
        return 0
    try:
        rows = con.execute(
            "select id, rtrim(coalesce(endpoint,''), '/') as k,"
            " case when coalesce(description,'') like '%Подтверждено уликой%'"
            "      then 1 else 0 end as shim,"
            " coalesce(position, 0) as pos"
            " from vulnerability where session_id=?"
            " order by k, shim asc, pos asc", (sid,)).fetchall()
        keep, drop = {}, []
        for vid, key, _shim, _pos in rows:
            if not key:
                continue
            if key in keep:
                drop.append(vid)
            else:
                keep[key] = vid
        if drop:
            con.executemany("delete from vulnerability where id=?",
                            [(d,) for d in drop])
            con.commit()
            _policy_log("dedupe_endpoint",
                        "sid=%s removed=%d" % (sid[-6:], len(drop)))
        return len(drop)
    except Exception as exc:  # noqa: BLE001
        _policy_log("dedupe_endpoint_err", "sid=%s err=%r" % (sid[-6:], exc))
        return 0
    finally:
        con.close()


'''
src = src[:start] + NEW + src[end:]

old_call = "    _dedupe_shim_rows(sid)\n    return n\n"
new_call = ("    _dedupe_shim_rows(sid)\n"
            "    _dedupe_endpoint_rows(sid)\n"
            "    return n\n")
if src.count(old_call) != 1:
    print("НЕ НАЙДЕН вызов в turn_end_hook: %d" % src.count(old_call),
          file=sys.stderr)
    sys.exit(3)
src = src.replace(old_call, new_call, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-deduprows-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-deduprows-" + stamp)
