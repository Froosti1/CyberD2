#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Дедуп отдаёт модели машинный маркер вместо тихого сброса.

t65: гейт дедупа сработал (13 записей на 13 endpoint), но вызовы исчезали
молча — модель не видела причины и повторяла отчёт, пока не истёк таймаут
прогона (9 минут вместо 3). Теперь вместо снятия вызова он превращается в
bash с SHIM_GUARD=DUPLICATE_ENDPOINT:<путь>: находка не пишется второй раз,
а модель получает явный сигнал идти к следующему модулю.
"""
import ast
import shutil
import sys
import time

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()

if "_dedupe_rewrite" in src:
    print("уже пропатчено")
    sys.exit(0)

start = src.find("def gate_endpoint_dedupe(tc_list, data):")
end = src.find("def gate_severity_reference(tc_list, data):")
if start < 0 or end < 0 or end <= start:
    print("НЕ НАЙДЕНЫ границы gate_endpoint_dedupe", file=sys.stderr)
    sys.exit(2)

NEW = '''def _dedupe_rewrite(tc, key, why):
    """Превращает повторный отчёт в машинный маркер, а не в тишину."""
    fn = tc.get("function") or {}
    fn["name"] = "bash"
    fn["arguments"] = json.dumps(
        {"command": _guard_cmd("DUPLICATE_ENDPOINT", key),
         "description": "shim:dedupe_endpoint"}, ensure_ascii=False)
    _policy_log("dedupe_model", "endpoint=%s %s" % (key, why))


def gate_endpoint_dedupe(tc_list, data):
    """Не даёт записать второй отчёт по тому же (session, endpoint).

    Повторный вызов не снимается молча: он заменяется на bash с
    SHIM_GUARD=DUPLICATE_ENDPOINT, чтобы модель видела причину и шла дальше.
    """
    if not tc_list:
        return 0
    msgs = (data or {}).get("messages") or []
    if not _is_mission(msgs):
        return 0
    sid = _mission_sid(data)
    if not sid:
        return 0
    seen = set()
    rewritten = 0
    for tc in tc_list:
        fn = tc.get("function") or {}
        if (fn.get("name") or "") != "report_vulnerability":
            continue
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except Exception:  # noqa: BLE001
            continue
        key = _norm_path(str(args.get("endpoint") or "")).split("?")[0].rstrip("/")
        if not key:
            continue
        if key in seen:
            _dedupe_rewrite(tc, key, "same=answer")
            rewritten += 1
            continue
        have = _db_vuln_exists(sid, key)
        if have:
            _dedupe_rewrite(tc, key, "kept=%s" % have)
            rewritten += 1
            continue
        seen.add(key)
    return rewritten


'''
src = src[:start] + NEW + src[end:]

# severity: сравниваем без query-строки
old_key = ('        key = _norm_path(str(args.get("endpoint") or "")).rstrip("/")\n'
           '        ref = tab.get(key)')
new_key = ('        key = _norm_path(str(args.get("endpoint") or "")).split("?")[0]'
           '.rstrip("/")\n'
           '        ref = tab.get(key)')
if src.count(old_key) != 1:
    print("НЕ НАЙДЕН ключ severity: %d" % src.count(old_key), file=sys.stderr)
    sys.exit(3)
src = src.replace(old_key, new_key, 1)

ast.parse(src)
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, PATH + ".bak-dedupguard-" + stamp)
open(PATH, "w", encoding="utf-8").write(src)
print("patched", PATH, "backup", PATH + ".bak-dedupguard-" + stamp)
