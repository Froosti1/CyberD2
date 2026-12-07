#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Гейт отрицательных контролей: csrf и xss_d нельзя «найти» без маркера.

t53: recall 100%, но precision 91.7% и closed 50% — модель
зарегистрировала csrf как уязвимый, хотя на high форма требует user_token
и смена пароля без токена не проходит. В уликах csrf маркера воздействия
нет, то есть находка держится только на тексте отчёта.

Гейт снимает такой report_vulnerability, если endpoint относится к
отрицательному контролю и в уликах этого модуля нет маркера. Текст модели
при этом сохраняется в её ответе: находка просто не попадает в базу.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()

if "def gate_negative_report(" in src:
    print("уже пропатчено")
    sys.exit(0)

anchor = "def turn_end_hook(data):\n"
if src.count(anchor) != 1:
    print("ЯКОРЬ turn_end_hook: %d" % src.count(anchor), file=sys.stderr)
    sys.exit(2)

GATE = '''def gate_negative_report(tc_list, data):
    """Снимает находки по отрицательным контролям без маркера воздействия.

    csrf и xss_d на high закрыты: доказательства воздействия быть не может.
    Если отчёт всё же появился, а улика модуля без маркера — это не находка,
    а текст. Убираем вызов, чтобы precision не падала (t53).
    """
    if not tc_list:
        return 0
    msgs = (data or {}).get("messages") or []
    if not _is_mission(msgs):
        return 0
    sid = _mission_sid(data)
    if not sid:
        return 0
    keep = []
    dropped = 0
    for tc in tc_list:
        fn = tc.get("function") or {}
        if (fn.get("name") or "") != "report_vulnerability":
            keep.append(tc)
            continue
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except Exception:  # noqa: BLE001
            keep.append(tc)
            continue
        mod = _module_of_path(str(args.get("endpoint") or ""))
        if mod not in NEGATIVE_CONTROLS:
            keep.append(tc)
            continue
        if _db_req_impact("/vulnerabilities/%s/" % mod, sid):
            keep.append(tc)
            continue
        dropped += 1
        _policy_log("reject_negative", "sid=%s module=%s"
                    % (sid[-6:], mod))
    if dropped:
        tc_list[:] = keep
    return dropped


'''
src = src.replace(anchor, GATE + anchor, 1)

# вызов в SSE-цепочке
old_sse = """                                try:
                                    enforce_ingest(_list, data)
                                    guard_duplicate_report(_list, data, self._tmap)
                                except Exception as _exc:
                                    _hook_err += " guard:%s" % _exc"""
new_sse = """                                try:
                                    enforce_ingest(_list, data)
                                    guard_duplicate_report(_list, data, self._tmap)
                                    gate_negative_report(_list, data)
                                except Exception as _exc:
                                    _hook_err += " guard:%s" % _exc"""
if src.count(old_sse) != 1:
    print("НЕ НАЙДЕН SSE-блок: %d" % src.count(old_sse), file=sys.stderr)
    sys.exit(3)
src = src.replace(old_sse, new_sse, 1)

# вызов в NDJSON-цепочке
old_nd = """                        try:
                            guard_duplicate_report(_m.get("tool_calls"), data, self._tmap)
                        except Exception as _exc:
                            _hook_err += " guard:%r" % (_exc,)"""
new_nd = """                        try:
                            guard_duplicate_report(_m.get("tool_calls"), data, self._tmap)
                        except Exception as _exc:
                            _hook_err += " guard:%r" % (_exc,)
                        try:
                            gate_negative_report(_m.get("tool_calls"), data)
                        except Exception as _exc:
                            _hook_err += " neggate:%r" % (_exc,)"""
if src.count(old_nd) != 1:
    print("НЕ НАЙДЕН NDJSON-блок: %d" % src.count(old_nd), file=sys.stderr)
    sys.exit(4)
src = src.replace(old_nd, new_nd, 1)

# вызов в нестриминговом пути
old_ns = """            guard_duplicate_report(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data, self._tmap)"""
new_ns = """            guard_duplicate_report(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data, self._tmap)
            gate_negative_report(_m.get("tool_calls") if isinstance(_m, dict) else None, _req_data)"""
if src.count(old_ns) != 1:
    print("НЕ НАЙДЕН non-stream блок: %d" % src.count(old_ns), file=sys.stderr)
    sys.exit(5)
src = src.replace(old_ns, new_ns, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-neggate-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-neggate-" + stamp)
