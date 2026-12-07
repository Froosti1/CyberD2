#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тесты гейта severity (5 кейсов) + проверка, что дедуп-гейт больше не
блокирует вызовы (дедуп переехал на уровень данных, см. test_dedupe_rows.py).
"""
import ast
import json
import os
import sqlite3
import sys
import tempfile

PATH = "/opt/llm-shim/llm_shim.py"
src = open(PATH, encoding="utf-8").read()
tree = ast.parse(src)
need = ("gate_severity_reference", "gate_endpoint_dedupe", "_ref_sev_table")
funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in need]
have = {n.name for n in funcs}
missing = set(need) - have
if missing:
    print("НЕТ ФУНКЦИЙ:", ", ".join(sorted(missing)))
    sys.exit(2)
code = "\n\n".join(ast.get_source_segment(src, n) for n in funcs)

tmp = tempfile.mkdtemp()
ref = os.path.join(tmp, "ref.json")
json.dump({"findings": [
    {"endpoint": "/vulnerabilities/exec/", "severity": "high", "cvss": 9.8},
    {"endpoint": "/vulnerabilities/xss_s/", "severity": "medium", "cvss": 6.1},
]}, open(ref, "w"))

ns = {
    "json": json, "re": __import__("re"), "sqlite3": sqlite3, "os": os,
    "SHIM_DB": os.path.join(tmp, "cs.db"),
    "REF_FILES": {"medium": ref, "high": ref, "low": ref},
    "_REF_SEV": {},
    "_policy_log": lambda k, m="": None,
    "_mission_level": lambda: "medium",
    "_is_mission": lambda msgs: True,
    "_mission_sid": lambda data: "ses_A",
    "_norm_path": lambda p: (p or "/").split("?")[0].rstrip("/") or "/",
}
exec(compile(code, "gates", "exec"), ns)
sev = ns["gate_severity_reference"]
dedupe = ns["gate_endpoint_dedupe"]


def call(name, args):
    return {"id": "c1", "type": "function",
            "function": {"name": name,
                         "arguments": json.dumps(args, ensure_ascii=False)}}


def rep(endpoint, severity="high", cvss=9.8):
    return call("report_vulnerability", {"endpoint": endpoint,
                                         "severity": severity,
                                         "cvss_score": cvss})


DATA = {"sid": "ses_A", "messages": [{"role": "user", "content": "Миссия"}]}
fails = []


def check(n, cond, msg):
    print("%s кейс %d: %s" % ("OK  " if cond else "FAIL", n, msg))
    if not cond:
        fails.append(n)


lst = [rep("/vulnerabilities/exec/", "high", 9.8)]
check(1, sev(lst, DATA) == 0
      and json.loads(lst[0]["function"]["arguments"])["severity"] == "high",
      "верная метка не тронута")

lst = [rep("/vulnerabilities/xss_s/", "high", 9.8)]
a = json.loads(lst[0]["function"]["arguments"])
n = sev(lst, DATA)
a = json.loads(lst[0]["function"]["arguments"])
check(2, n == 1 and a["severity"] == "medium" and abs(a["cvss_score"] - 6.1) < 1e-6,
      "high -> medium по эталону")

lst = [rep("/vulnerabilities/exec/", "low", 3.7)]
n = sev(lst, DATA)
a = json.loads(lst[0]["function"]["arguments"])
check(3, n == 1 and a["severity"] == "high" and abs(a["cvss_score"] - 9.8) < 1e-6,
      "low -> high по эталону")

lst = [rep("/vulnerabilities/nonexistent/", "critical", 9.9)]
check(4, sev(lst, DATA) == 0, "endpoint вне эталона не тронут")

lst = [rep("/vulnerabilities/exec/")]
before = json.loads(lst[0]["function"]["arguments"])
n = dedupe(lst, DATA)
after = lst[0]["function"]["arguments"]
check(5, n == 0 and lst[0]["function"]["name"] == "report_vulnerability"
      and before == json.loads(after),
      "дедуп-гейт не блокирует и не переписывает вызов")

print(json.dumps({"cases": 5, "failed": fails,
                  "status": "OK" if not fails else "FAIL"}, ensure_ascii=False))
sys.exit(0 if not fails else 1)
