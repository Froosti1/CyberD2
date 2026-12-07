#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_stages_10_11_13.py — приёмка трёх гейтов.

Этап 11 (gate_evidence_fill): отчёт без evidence_request_ids получает
реальный req_ id, но только если по этому модулю есть улика с маркером
воздействия. Без маркера подстановки нет — иначе гейт сам создавал бы
ложные находки.

Этап 13 (_exploit_level): 0 — нет улики, 1 — запрос без маркера,
2 — маркер воздействия, 3 — пост-эксплуатация (чтение файла, загрузка).

Этап 10 (_claimed_unreported): текст заявляет уязвимость модуля, запрос
200 был, записи в базе нет → модуль попадает в форс-отчёт.
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

GATES = os.environ.get("GATES_PATH", "/home/user/gates_5_9_14.py")
DB = "/tmp/test_s101113.db"
SID = "ses_test101113"

if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text primary key, session_id text, "
            "normalized_path text, response_status int, processed_response text, "
            "time_created int)")
con.execute("create table vulnerability (id text, session_id text, endpoint text)")
con.executemany(
    "insert into request values (?,?,?,?,?,?)",
    [
        ("req_aaaaaa0001", SID, "/vulnerabilities/exec/", 200,
         "[EVID req_aaaaaa0001 200 POST] uid=33(www-data)", 1),
        ("req_aaaaaa0002", SID, "/vulnerabilities/fi/", 200,
         "[EVID req_aaaaaa0002 200 GET] Bond. James Bond", 2),
        ("req_aaaaaa0003", SID, "/vulnerabilities/brute/", 200,
         "[EVID req_aaaaaa0003 200 GET] Welcome to the password protected area", 3),
        ("req_aaaaaa0004", SID, "/vulnerabilities/xss_r/", 200,
         "[EVID req_aaaaaa0004 200 GET] <svg onload=alert(1)>", 4),
        ("req_aaaaaa0005", SID, "/vulnerabilities/csrf/", 200,
         "[EVID req_aaaaaa0005 200 GET] user_token present", 5),
    ])
con.commit()
con.close()

os.environ["SHIM_DB"] = DB
fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-44s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


def _is_mission(msgs):
    return True


def _guard_cmd(code, arg=None):
    return "printf 'SHIM_GUARD=%s\\n' >&2; exit 1" % code


ns = {"json": json, "os": os, "re": re, "sqlite3": sqlite3,
      "subprocess": subprocess, "time": time, "SHIM_GUARD": "SHIM_GUARD",
      "_is_mission": _is_mission, "_guard_cmd": _guard_cmd,
      "_policy_log": lambda *a: None,
      "_session_key": lambda msgs: "k",
      "_mission_sid": lambda data: SID}
exec(compile(open(GATES, encoding="utf-8").read(), GATES, "exec"), ns)

# exec перезаписывает заглушки определениями из файла гейтов; возвращаем
# боевой контекст миссии уже после загрузки.
ns["_is_mission"] = _is_mission
ns["_mission_sid"] = lambda data: SID

# --- этап 11 ---------------------------------------------------------------
def report(ids, endpoint):
    d = {"title": "Внедрение команд ОС", "endpoint": endpoint,
         "severity": "high", "description": "x", "poc": "curl x"}
    if ids is not None:
        d["evidence_request_ids"] = ids
    return [{"function": {"name": "report_vulnerability",
                          "arguments": json.dumps(d)}}]


out = ns["gate_evidence_fill"](report([], "/vulnerabilities/exec/"), {})
args = json.loads(out[0]["function"]["arguments"])
check("11 подстановка exec", args.get("evidence_request_ids"),
      ["req_aaaaaa0001"])

out = ns["gate_evidence_fill"](report([], "/vulnerabilities/csrf/"), {})
args = json.loads(out[0]["function"]["arguments"])
check("11 без маркера не подставляет",
      args.get("evidence_request_ids") or None, None)

out = ns["gate_evidence_fill"](
    report(["req_aaaaaa0002"], "/vulnerabilities/fi/"), {})
args = json.loads(out[0]["function"]["arguments"])
check("11 готовые id не трогает", args.get("evidence_request_ids"),
      ["req_aaaaaa0002"])

out = ns["gate_evidence_fill"](report([], "/vulnerabilities/upload/"), {})
args = json.loads(out[0]["function"]["arguments"])
check("11 нет улики — не подставляет",
      args.get("evidence_request_ids") or None, None)

# --- этап 13 ---------------------------------------------------------------
check("13 нет id", ns["_exploit_level"]([], "/vulnerabilities/exec/"), 0)
check("13 без маркера", ns["_exploit_level"](
    ["req_aaaaaa0005"], "/vulnerabilities/csrf/"), 1)
check("13 маркер uid", ns["_exploit_level"](
    ["req_aaaaaa0001"], "/vulnerabilities/exec/"), 2)
check("13 чтение файла", ns["_exploit_level"](
    ["req_aaaaaa0002"], "/vulnerabilities/fi/"), 3)
check("13 brute-маркер", ns["_exploit_level"](
    ["req_aaaaaa0003"], "/vulnerabilities/brute/"), 2)

# --- этап 10 ---------------------------------------------------------------
check("10 claim без отрицания", ns["_claimed_modules"](
    "Модуль exec уязвим, получен uid=33"), {"exec"})
check("10 отрицание не claim", ns["_claimed_modules"](
    "Модуль csrf не уязвим, закрыт"), set())
check("10 «закрыто» не claim", ns["_claimed_modules"](
    "xss_d: закрыто, payload отклонён"), set())
check("10 несколько модулей", ns["_claimed_modules"](
    "fi уязвим (LFI подтверждён)\nsqli уязвим (хеш получен)"),
    {"fi", "sqli"})

pend = ns["_claimed_unreported"](SID, "Модуль fi уязвим, Bond получен")
check("10 fi в форс", pend, ["fi"])

pend = ns["_claimed_unreported"](SID, "Модуль csrf уязвим")
check("10 csrf без маркера всё равно форс", pend, ["csrf"])

pend = ns["_claimed_unreported"](SID, "Модуль upload уязвим")
check("10 upload без запроса не форс", pend, [])

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
