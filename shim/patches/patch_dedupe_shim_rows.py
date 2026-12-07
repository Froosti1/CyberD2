#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Убирает дубли, которые создаёт сам шим.

t47/t48: шим записывает находку на завершении хода, а через несколько
ходов модель регистрирует тот же модуль своим report_vulnerability —
панель вставляет вторую строку, потому что про наш idempotency не знает.
Штатный guard_duplicate_report отключён намеренно (он блокировал пакетную
регистрацию), поэтому чистим узко: удаляем только строки шима
(description LIKE '%Подтверждено уликой%'), если для того же
(session_id, endpoint) есть строка модели.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

if "def _dedupe_shim_rows(" in src:
    print("уже пропатчено")
    sys.exit(0)

anchor = "def turn_end_hook(data):\n"
if src.count(anchor) != 1:
    print("ЯКОРЬ turn_end_hook: %d" % src.count(anchor), file=sys.stderr)
    sys.exit(2)

HELPER = '''def _dedupe_shim_rows(sid):
    """Удаляет строки шима, продублированные отчётом модели.

    Трогает только записи с описанием «Подтверждено уликой» — то есть
    созданные _sql_register_vuln. Отчёт модели остаётся: он подробнее.
    """
    try:
        con = sqlite3.connect(SHIM_DB, timeout=5)
    except Exception:  # noqa: BLE001
        return 0
    try:
        cur = con.execute(
            "delete from vulnerability where id in ("
            " select s.id from vulnerability s join vulnerability m"
            "   on s.session_id = m.session_id"
            "  and rtrim(coalesce(s.endpoint,''), '/') ="
            "      rtrim(coalesce(m.endpoint,''), '/')"
            "  and s.id <> m.id"
            " where s.session_id = ?"
            "   and s.description like '%Подтверждено уликой%'"
            "   and m.description not like '%Подтверждено уликой%')",
            (sid,))
        n = cur.rowcount or 0
        con.commit()
        if n:
            _policy_log("dedupe_shim", "sid=%s removed=%d" % (sid[-6:], n))
        return n
    except Exception as exc:  # noqa: BLE001
        _policy_log("dedupe_err", "sid=%s err=%r" % (sid[-6:], exc))
        return 0
    finally:
        con.close()


'''
src = src.replace(anchor, HELPER + anchor, 1)

old = '''    n = _register_confirmed(sid)
    if n:
        _policy_log("turn_end", "sid=%s registered=%d" % (sid[-6:], n))
    return n
'''
new = '''    n = _register_confirmed(sid)
    if n:
        _policy_log("turn_end", "sid=%s registered=%d" % (sid[-6:], n))
    _dedupe_shim_rows(sid)
    return n
'''
if old not in src:
    print("НЕ НАЙДЕН хвост turn_end_hook", file=sys.stderr)
    sys.exit(3)
src = src.replace(old, new, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-dedupe2-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched %s backup=%s delta=+%d"
      % (PATH, PATH + ".bak-dedupe2-" + stamp, len(src) - len(orig)))
