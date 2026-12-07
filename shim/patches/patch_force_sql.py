#!/usr/bin/env python3
"""Детерминированная регистрация находки прямо в БД панели.

t39/t40: force_direct синтезировал вызов, но панель его не исполняла.
t41: из 6 инъекций исполнились 3. t42: из 2 — ни одна. Инъекция в поток
панели нестабильна, а миссия должна заканчиваться с записанными находками.

Решение: по модулю с подтверждённым маркером воздействия шим сам вставляет
строку в таблицу vulnerability (status=draft). Операция идемпотентна:
повторная проверка идёт по session_id + endpoint.
"""
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

if "_sql_register_vuln" in src:
    print("уже пропатчено")
    sys.exit(0)

# 1. uuid для id
if "\nimport uuid\n" not in src:
    src = src.replace("\nimport time\n", "\nimport time\nimport uuid\n", 1)
    if "\nimport uuid\n" not in src:
        src = src.replace("\nimport json\n", "\nimport json\nimport uuid\n", 1)

anchor = "def force_report_direct(data):"
if anchor not in src:
    print("НЕ НАЙДЕН force_report_direct", file=sys.stderr)
    sys.exit(2)

helper = '''_FORCE_SQL_STATE = {}


def _sql_register_vuln(sid, mod, rid, meta, title, cwe, sev, cvss, desc, lvl):
    """Вставляет находку в БД панели, если её там ещё нет.

    Возвращает id записи или None. Идемпотентно по (session_id, endpoint).
    """
    path = "/vulnerabilities/%s/" % mod
    try:
        con = sqlite3.connect(SHIM_DB, timeout=5)
    except Exception:
        return None
    try:
        have = con.execute(
            "select id from vulnerability where session_id=? and endpoint=?",
            (sid, path)).fetchone()
        if have:
            return have[0]
        m = re.search(r"impact=([^\\s\\]]+)", meta or "")
        marker = m.group(1) if m else "маркер присутствует"
        pos = con.execute(
            "select coalesce(max(position),0)+1 from vulnerability"
            " where session_id=?", (sid,)).fetchone()[0]
        now = int(time.time() * 1000)
        vid = "vul_" + uuid.uuid4().hex[:24]
        con.execute(
            "insert into vulnerability (id, session_id, message_id, severity,"
            " title, description, cwe_id, recommendation, status, position,"
            " time_created, time_updated, poc, steps_to_reproduce, endpoint,"
            " cvss, evidence_request_ids, source_agent)"
            " values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (vid, sid, None, sev, title,
             "%s Подтверждено уликой %s (impact=%s). Уровень воздействия %d."
             % (desc, rid, marker, lvl),
             cwe,
             "Устранить причину: параметризация SQL, экранирование вывода, "
             "проверка типов загружаемых файлов, ограничение попыток входа.",
             "draft", pos, now, now,
             "Запрос %s из сессии; ответ содержит impact=%s." % (rid, marker),
             "1. Войти в DVWA (admin/password), security=high.\\n"
             "2. Выполнить запрос к %s (улика %s).\\n"
             "3. Убедиться в маркере воздействия в ответе." % (path, rid),
             path, cvss, json.dumps([rid]), "cyberstrike"))
        con.commit()
        _policy_log("force_sql", "sid=%s module=%s req=%s level=%d id=%s"
                    % (sid[-6:], mod, rid, lvl, vid))
        return vid
    except Exception as exc:  # noqa: BLE001
        _policy_log("force_sql_err", "module=%s err=%r" % (mod, exc))
        return None
    finally:
        con.close()


'''
src = src.replace(anchor, helper + anchor, 1)

# 2. Вызов из force_report_call на первой попытке по модулю
old = """    if pend:
        mod = pend[0]
"""
new = """    if pend:
        # Детерминированная запись по всем модулям с подтверждённым
        # воздействием: не зависим от того, исполнит ли панель
        # синтезированный tool_call.
        for _m in pend:
            _k = sid + "|" + _m
            if _FORCE_SQL_STATE.get(_k):
                continue
            _row = _db_impact_row("/vulnerabilities/%s/" % _m, sid)
            if _row and _row[0]:
                _rid, _meta = _row
                _tpl = REPORT_TEMPLATE.get(_m)
                if _tpl:
                    _t, _c, _s, _cv, _d = _tpl
                    _sql_register_vuln(
                        sid, _m, _rid, _meta, _t, _c, _s, _cv, _d,
                        _exploit_level([_rid], "/vulnerabilities/%s/" % _m))
            _FORCE_SQL_STATE[_k] = 1
        mod = pend[0]
"""
if old not in src:
    print("НЕ НАЙДЕН блок pend", file=sys.stderr)
    sys.exit(3)
src = src.replace(old, new, 1)

stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-sql-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-sql-" + stamp)
