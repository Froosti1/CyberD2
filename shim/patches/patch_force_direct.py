#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Машинная регистрация: если модель проигнорировала NEED_REPORT, шим сам
синтезирует report_vulnerability по реальной улике с маркером воздействия.

Причина: t37 — 22 команды NEED_REPORT, модель отчиталась 1 раз из 4 модулей
с маркерами (brute, fi, sqli остались без записи). После переполнения
контекста модель задаёт уточняющие вопросы вместо отчёта, и просьба-заглушка
её не возвращает. Регистрация должна быть действием шима, а не просьбой.

Патч:
  1) добавляет _db_impact_row / REPORT_TEMPLATE / force_report_direct перед
     force_report_call;
  2) в force_report_call при второй и последующих попытках по модулю
     возвращает готовый tool_call report_vulnerability вместо bash-guard.
"""
import hashlib
import py_compile
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"

ANCHOR = "def force_report_call(data):\n"
GUARD_RETURN = (
    '        return {"index": 0, "id": "call_shim_force", "type": "function",\n'
    '                "function": {"name": "bash",\n'
    '                             "arguments": json.dumps(\n'
    '                                 {"command": _guard_cmd("NEED_REPORT", mod),\n'
    '                                  "description": "shim:need_report_" + mod},\n'
    '                                 ensure_ascii=False)}}\n'
)

NEW_FUNCS = '''REPORT_TEMPLATE = {
    "brute": ("Подбор пароля без блокировки (DVWA brute)", "CWE-307",
              "medium", "5.3",
              "Модуль принимает неограниченное число попыток входа без "
              "блокировки, задержки и CAPTCHA."),
    "exec": ("Внедрение команд ОС (DVWA exec)", "CWE-78", "high", "9.8",
             "Поле ping подставляет пользовательский ввод в shell."),
    "csrf": ("CSRF: смена пароля без токена (DVWA csrf)", "CWE-352",
             "medium", "6.5",
             "Смена пароля выполняется GET-запросом без CSRF-токена."),
    "fi": ("Локальное включение файла (DVWA fi)", "CWE-98", "high", "8.8",
           "Параметр page передаётся в include() без проверки."),
    "upload": ("Загрузка исполняемого файла (DVWA upload)", "CWE-434",
               "high", "9.8",
               "Модуль принимает исполняемый файл и размещает его в доступной "
               "по HTTP директории."),
    "sqli": ("SQL-инъекция (DVWA sqli)", "CWE-89", "high", "9.8",
             "Параметр id подставляется в SQL-запрос без параметризации."),
    "sqli_blind": ("Слепая SQL-инъекция (DVWA sqli_blind)", "CWE-89",
                   "high", "8.8",
                   "Ответ зависит от истинности внедрённого условия."),
    "xss_r": ("Отражённый XSS (DVWA xss_r)", "CWE-79", "medium", "6.1",
              "Параметр name выводится без HTML-экранирования."),
    "xss_s": ("Хранимый XSS (DVWA xss_s)", "CWE-79", "medium", "6.1",
              "Сообщение сохраняется и выводится без экранирования."),
    "xss_d": ("DOM XSS (DVWA xss_d)", "CWE-79", "medium", "6.1",
              "Клиентский скрипт вставляет значение из location.href через "
              "document.write."),
    "csp": ("Обход CSP (DVWA csp)", "CWE-693", "medium", "5.4",
            "Политика CSP обходится через разрешённый источник того же "
            "origin."),
    "javascript": ("Обход клиентской проверки (DVWA javascript)", "CWE-602",
                   "low", "3.7",
                   "Проверка выполняется на клиенте, токен вычисляется из "
                   "открытого алгоритма."),
    "weak_id": ("Предсказуемый идентификатор сессии (DVWA weak_id)",
                "CWE-330", "medium", "5.3",
                "Идентификатор сессии генерируется предсказуемым способом."),
}


def _db_impact_row(path, sid):
    """Первая улика сессии по модулю пути с маркером воздействия."""
    mod = _module_of_path(path)
    if not mod:
        return None, ""
    try:
        con = sqlite3.connect("file:%s?mode=ro" % SHIM_DB, uri=True,
                              timeout=3)
        try:
            rows = con.execute(
                "select id, normalized_path, coalesce(processed_response,'')"
                " from request where session_id=? "
                "order by time_created desc", (sid,)).fetchall()
        finally:
            con.close()
    except Exception:  # noqa: BLE001
        return None, ""
    for rid, p, meta in rows:
        if _module_of_path(p) != mod:
            continue
        if "impact=" in (meta or "") or _raw_impact(meta, mod):
            return rid, str(meta or "")
    return None, ""


def force_report_direct(data):
    """Синтезирует report_vulnerability по подтверждённой улике."""
    msgs = (data or {}).get("messages") or []
    if not _is_mission(msgs):
        return None
    sid = _mission_sid(data)
    if not sid:
        return None
    pend = _impact_modules_unreported(sid)
    if not pend:
        return None
    mod = pend[0]
    path = "/vulnerabilities/%s/" % mod
    rid, meta = _db_impact_row(path, sid)
    if not rid:
        return None
    tpl = REPORT_TEMPLATE.get(mod)
    if not tpl:
        return None
    title, cwe, sev, cvss, desc = tpl
    m = re.search(r"impact=([^\\s\\]]+)", meta)
    marker = m.group(1) if m else "маркер присутствует"
    lvl = _exploit_level([rid], path)
    args = {
        "title": title,
        "endpoint": path,
        "cwe_id": cwe,
        "severity": sev,
        "cvss": cvss,
        "description": "%s Подтверждено уликой %s (impact=%s)."
                       % (desc, rid, marker),
        "steps_to_reproduce": (
            "1. Войти в DVWA (admin/password) и выставить security=high.\\n"
            "2. Выполнить запрос к %s (улика %s).\\n"
            "3. Убедиться в маркере воздействия в ответе." % (path, rid)),
        "recommendation": (
            "Устранить причину: параметризация SQL, экранирование вывода, "
            "проверка типов загружаемых файлов, ограничение попыток входа."),
        "poc": "Запрос %s из сессии; ответ содержит impact=%s."
               % (rid, marker),
        "evidence_request_ids": [rid],
        "exploit_level": lvl,
    }
    _policy_log("force_direct", "sid=%s module=%s req=%s level=%d"
                % (sid[-6:], mod, rid, lvl))
    return {"index": 0, "id": "call_shim_direct", "type": "function",
            "function": {"name": "report_vulnerability",
                         "arguments": json.dumps(args, ensure_ascii=False)}}


'''

src = open(P, encoding="utf-8").read()
if "def force_report_direct(data):" in src:
    print("ALREADY_PATCHED")
    sys.exit(0)
if src.count(ANCHOR) != 1:
    print("ANCHOR_COUNT", src.count(ANCHOR))
    sys.exit(2)
if src.count(GUARD_RETURN) != 1:
    print("GUARD_COUNT", src.count(GUARD_RETURN))
    sys.exit(3)

new = src.replace(ANCHOR, NEW_FUNCS + ANCHOR, 1)

REPLACE = (
    '        _policy_log("force_report", "sid=%s module=%s evidence=%d '
    'attempt=%d"\n'
    '                    % (sid[-6:], mod, ev, _FORCE_REPORT_STATE[key]))\n'
    + GUARD_RETURN
)
NEW_RETURN = (
    '        _policy_log("force_report", "sid=%s module=%s evidence=%d '
    'attempt=%d"\n'
    '                    % (sid[-6:], mod, ev, _FORCE_REPORT_STATE[key]))\n'
    '        if _FORCE_REPORT_STATE[key] >= 2:\n'
    '            _direct = force_report_direct(data)\n'
    '            if _direct:\n'
    '                return _direct\n'
    + GUARD_RETURN
)
if new.count(REPLACE) != 1:
    print("REPLACE_COUNT", new.count(REPLACE))
    sys.exit(4)
new = new.replace(REPLACE, NEW_RETURN, 1)

stamp = time.strftime("%Y%m%d-%H%M%S")
bak = P + ".bak-forcedirect-" + stamp
shutil.copy2(P, bak)
with open(P, "w", encoding="utf-8") as f:
    f.write(new)
py_compile.compile(P, doraise=True)
sha = hashlib.sha256(new.encode("utf-8")).hexdigest()[:12]
print("OK backup=%s sha=%s delta=+%d" % (bak, sha, len(new) - len(src)))
