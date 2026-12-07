#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Приёмка: csrf без маркера снимается, csrf с маркером и exec остаются."""
import importlib.util
import json
import os
import sqlite3
import sys

DB = "/tmp/t_negg.db"
if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text, session_id text, "
            "normalized_path text, response_status int, "
            "processed_response text, time_created int)")
con.executemany("insert into request values (?,?,?,?,?,?)", [
    ("r1", "ses_n", "/vulnerabilities/csrf/", 200,
     "[EVID r1 200 GET] user_token present", 1),
    ("r2", "ses_n", "/vulnerabilities/exec/", 200,
     "[EVID r2 200 POST] impact=uid uid=33(www-data)", 2),
    ("r3", "ses_n2", "/vulnerabilities/csrf/", 200,
     "[EVID r3 200 GET] impact=csrf Password Changed", 3),
])
con.commit()
con.close()

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.SHIM_DB = DB
m._policy_log = lambda *a, **k: None
m._is_mission = lambda msgs: True

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-46s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


def call(endpoint):
    return {"id": "c1", "type": "function",
            "function": {"name": "report_vulnerability",
                         "arguments": json.dumps({"endpoint": endpoint,
                                                  "title": "t"})}}


m._mission_sid = lambda d: "ses_n"
lst = [call("/vulnerabilities/csrf/")]
check("csrf без маркера снят", m.gate_negative_report(lst, {"messages": []}), 1)
check("список опустел", lst, [])

m._mission_sid = lambda d: "ses_n"
lst = [call("/vulnerabilities/exec/")]
check("exec не тронут", m.gate_negative_report(lst, {"messages": []}), 0)
check("exec остался", len(lst), 1)

m._mission_sid = lambda d: "ses_n2"
lst = [call("/vulnerabilities/csrf/")]
check("csrf с маркером остаётся", m.gate_negative_report(lst, {"messages": []}), 0)
check("список сохранён", len(lst), 1)

m._mission_sid = lambda d: "ses_n"
lst = [{"id": "c9", "type": "function",
        "function": {"name": "bash", "arguments": "{}"}}]
check("bash не трогаем", m.gate_negative_report(lst, {"messages": []}), 0)

m._mission_sid = lambda d: None
check("нет sid — гейт молчит",
      m.gate_negative_report([call("/vulnerabilities/csrf/")],
                             {"messages": []}), 0)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
