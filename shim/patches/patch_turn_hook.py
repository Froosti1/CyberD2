#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Хук на завершение хода: регистрация подтверждённого без оглядки на покрытие.

t46: маркеры воздействия были по 11 модулям, записалось 2 (recall 18.2%).
Причина: детерминированная запись жила внутри force_report_call, а тот
вызывается только когда покрытие уже 13/13. В t46 покрытие застряло на
12/13 (xss_d не отработал), миссия закончилась — и регистрация не
вызывалась ни разу. Проверено вручную: тот же force_report_call по той же
сессии записал сразу 9 находок (стало 11 из 11).

Что делает патч:
  1) _register_confirmed(sid) — идемпотентная запись по всем модулям с
     маркером воздействия; вынесена из force_report_call;
  2) turn_end_hook(data) — вызывается на каждом завершении хода;
  3) хук встроен в четыре точки: начало обработки запроса, SSE-финал,
     NDJSON-финал, нестриминговый финал;
  4) починен _req_data в NDJSON-ветке: имя присваивалось ниже, поэтому
     ветка падала с NameError и весь финальный разбор молча пропускался.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
orig = src

if "def turn_end_hook(" in src:
    print("уже пропатчено")
    sys.exit(0)

# ---------- 1. новые функции перед force_report_call ----------
anchor = "def force_report_call(data):\n"
if src.count(anchor) != 1:
    print("ЯКОРЬ force_report_call: %d" % src.count(anchor), file=sys.stderr)
    sys.exit(2)

NEW = '''def _register_confirmed(sid):
    """Идемпотентно записывает находки по всем модулям с маркером.

    Возвращает число новых записей. Повторный вызов ничего не дублирует:
    _impact_modules_unreported уже исключает зарегистрированные модули.
    """
    n = 0
    try:
        pend = _impact_modules_unreported(sid)
    except Exception as exc:  # noqa: BLE001
        _policy_log("reg_err", "sid=%s step=list err=%r" % (sid[-6:], exc))
        return 0
    for m in pend:
        try:
            row = _db_impact_row("/vulnerabilities/%s/" % m, sid)
            if not (row and row[0]):
                continue
            rid, meta = row
            tpl = REPORT_TEMPLATE.get(m)
            if not tpl:
                continue
            t, c, s, cv, d = tpl
            vid = _sql_register_vuln(
                sid, m, rid, meta, t, c, s, cv, d,
                _exploit_level([rid], "/vulnerabilities/%s/" % m))
            if vid:
                n += 1
        except Exception as exc:  # noqa: BLE001
            _policy_log("reg_err", "sid=%s module=%s err=%r"
                        % (sid[-6:], m, exc))
    return n


def turn_end_hook(data):
    """Хук завершения хода. Регистрирует подтверждённое независимо от покрытия.

    Смысл: миссия может закончиться на 12/13 или оборваться на лимите
    ходов — уже снятые улики должны быть зарегистрированы. Хук ничего не
    решает про отчёты модели и не мешает им: он только дописывает то, что
    подтверждено маркером воздействия.
    """
    msgs = (data or {}).get("messages") or []
    try:
        if not _is_mission(msgs):
            return 0
    except Exception:  # noqa: BLE001
        return 0
    sid = _mission_sid(data)
    if not sid:
        return 0
    n = _register_confirmed(sid)
    if n:
        _policy_log("turn_end", "sid=%s registered=%d" % (sid[-6:], n))
    return n


'''
src = src.replace(anchor, NEW + anchor, 1)

# ---------- 2. inline-цикл -> _register_confirmed ----------
old_loop = '''    if pend:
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
'''
new_loop = '''    if pend:
        # Детерминированная запись по всем модулям с подтверждённым
        # воздействием: не зависим от того, исполнит ли панель
        # синтезированный tool_call.
        _register_confirmed(sid)
        mod = pend[0]
'''
if old_loop not in src:
    print("НЕ НАЙДЕН inline-цикл регистрации", file=sys.stderr)
    sys.exit(3)
src = src.replace(old_loop, new_loop, 1)

# ---------- 3. вызов из начала обработки запроса ----------
a1 = """                    _dbg_shape(data)
                    _n_demo = _strip_demo_example(data.get("messages") or [])"""
r1 = """                    _dbg_shape(data)
                    # Хук завершения хода: к началу нового запроса все улики
                    # предыдущего уже в базе — регистрируем подтверждённое.
                    try:
                        turn_end_hook(data)
                    except Exception:
                        pass
                    _n_demo = _strip_demo_example(data.get("messages") or [])"""
if src.count(a1) != 1:
    print("ЯКОРЬ proxy-entry: %d" % src.count(a1), file=sys.stderr)
    sys.exit(4)
src = src.replace(a1, r1, 1)

# ---------- 4. SSE-финал ----------
a2 = """                            if _ch.get("finish_reason") and not self._tc_seen:
                                _tc = synth_tool_call("".join(self._buf), self._tmap)"""
r2 = """                            if _ch.get("finish_reason"):
                                # Хук завершения хода: регистрируем всё, что
                                # подтверждено уликами, до решения о покрытии.
                                try:
                                    turn_end_hook(data)
                                except Exception:
                                    pass
                            if _ch.get("finish_reason") and not self._tc_seen:
                                _tc = synth_tool_call("".join(self._buf), self._tmap)"""
if src.count(a2) != 1:
    print("ЯКОРЬ SSE-финал: %d" % src.count(a2), file=sys.stderr)
    sys.exit(5)
src = src.replace(a2, r2, 1)

# ---------- 5. NDJSON-финал + починка _req_data ----------
a3 = """                    elif isinstance(_m, dict) and obj.get("done") and not any_tc:
                        _tc = synth_tool_call(_m.get("content") or "", self._tmap)
                        if not _tc:
                            _tc = force_report_tool(_req_data)"""
r3 = """                    elif isinstance(_m, dict) and obj.get("done") and not any_tc:
                        try:
                            turn_end_hook(data)
                        except Exception:
                            pass
                        _tc = synth_tool_call(_m.get("content") or "", self._tmap)
                        if not _tc:
                            _tc = force_report_tool(data)"""
if src.count(a3) != 1:
    print("ЯКОРЬ NDJSON-финал: %d" % src.count(a3), file=sys.stderr)
    sys.exit(6)
src = src.replace(a3, r3, 1)

# ---------- 6. нестриминговый финал ----------
a4 = """            if isinstance(_m, dict) and not _m.get("tool_calls"):
                _tc = synth_tool_call(_m.get("content") or "", self._tmap)"""
r4 = """            if isinstance(_m, dict) and not _m.get("tool_calls"):
                try:
                    turn_end_hook(_req_data)
                except Exception:
                    pass
                _tc = synth_tool_call(_m.get("content") or "", self._tmap)"""
if src.count(a4) != 1:
    print("ЯКОРЬ non-stream: %d" % src.count(a4), file=sys.stderr)
    sys.exit(7)
src = src.replace(a4, r4, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-turn-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched %s backup=%s delta=+%d" % (PATH, PATH + ".bak-turn-" + stamp,
                                          len(src) - len(orig)))
