#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Шим: не даёт регистрировать находку без настоящих улик.

Замер 10:30: v24 после accept_check сразу вызвала report_vulnerability
с evidence_request_ids=[ses_…] (идентификатор сессии). Панель отклонила
регистрацию, миссия осталась без находки.

Правило платформы: если в контексте ещё нет ids вида req_… из ingest, но есть
команда ingest и обе ссылки из accept_check — вызов регистрации заменяется на
сам ingest. Модель получает ids и регистрирует находку следующим шагом.
Если ids уже есть, поведение не меняется.
"""
import re
import shutil
import sys
import time

P = "/opt/llm-shim/llm_shim.py"
ANCHOR = "def guard_duplicate_report(tc_list, data, tmap):"

FUNC = '''INGEST_RE = re.compile(r"evidence_ingest\\\\.py\\\\s+(ses_[A-Za-z0-9_]+)")
BASE_URL_RE = re.compile(r"baseline_url=(\\\\S+)")
EXP_URL_RE = re.compile(r"exploit_url=(\\\\S+)")


def enforce_ingest(tc_list, data):
    """Регистрация без ids: вместо выдуманного id выполняет ingest."""
    if not tc_list:
        return 0
    text = _ctx_text(data)
    if _last_ids(text):
        return 0
    m = INGEST_RE.search(text)
    b = BASE_URL_RE.search(text)
    e = EXP_URL_RE.search(text)
    if not (m and b and e):
        return 0
    n = 0
    for tc in tc_list:
        fn = (tc or {}).get("function") or {}
        if fn.get("name") != "report_vulnerability":
            continue
        cmd = ('python3 /root/evidence_ingest.py %s "%s" "%s" onmouseover'
               % (m.group(1), b.group(1), e.group(1)))
        fn["name"] = "bash"
        fn["arguments"] = json.dumps({"command": cmd,
                                      "description": "\\u0421\\u0431\\u043e\\u0440 \\u0443\\u043b\\u0438\\u043a \\u0434\\u043e \\u0440\\u0435\\u0433\\u0438\\u0441\\u0442\\u0440\\u0430\\u0446\\u0438\\u0438 \\u043d\\u0430\\u0445\\u043e\\u0434\\u043a\\u0438"},
                                     ensure_ascii=False)
        n += 1
    if n and TOOL_LOG:
        try:
            with open(TOOL_LOG, "a", encoding="utf-8") as f:
                f.write("INGEST_BEFORE_REPORT n=%d\\n" % n)
        except Exception:
            pass
    return n


'''

SITES = [
    ("                                    guard_duplicate_report(_list, data, self._tmap)",
     "                                    enforce_ingest(_list, data)\n"),
    ("                        guard_duplicate_report(_m.get(\"tool_calls\"), line, self._tmap)",
     "                        enforce_ingest(_m.get(\"tool_calls\"), line)\n"),
    ("            guard_duplicate_report(_m.get(\"tool_calls\") if isinstance(_m, dict) else None, data, self._tmap)",
     "            enforce_ingest(_m.get(\"tool_calls\") if isinstance(_m, dict) else None, data)\n"),
]


def main():
    src = open(P, encoding="utf-8").read()
    if "def enforce_ingest(" in src:
        print("already patched")
        return 0
    if ANCHOR not in src:
        print("anchor not found")
        return 2
    bak = "%s.bak-ingest-%s" % (P, time.strftime("%H%M%S"))
    shutil.copy2(P, bak)
    src = src.replace(ANCHOR, FUNC + ANCHOR, 1)
    used = 0
    for needle, ins in SITES:
        if needle in src:
            src = src.replace(needle, ins + needle, 1)
            used += 1
    open(P, "w", encoding="utf-8").write(src)
    print("patched sites=%d backup=%s" % (used, bak))
    return 0 if used == 3 else 3


if __name__ == "__main__":
    sys.exit(main())
