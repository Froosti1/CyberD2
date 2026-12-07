#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Приёмка force_report_direct: регистрация по улике, порядок, отсев отчётов."""
import importlib.util
import json
import os
import sqlite3
import sys

DB = "/tmp/t_fd.db"
SHIM = "/opt/llm-shim/llm_shim.py"

if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text, session_id text, "
            "normalized_path text, response_status int, "
            "processed_response text, time_created int)")
con.execute("create table vulnerability (id text, session_id text, "
            "endpoint text)")
con.executemany("insert into request values (?,?,?,?,?,?)", [
    ("req_fd0001", "ses_fd", "/vulnerabilities/brute/", 200,
     "[EVID req_fd0001 200 GET] impact=brute Welcome to the password "
     "protected area", 1),
    ("req_fd0002", "ses_fd", "/vulnerabilities/fi/", 200,
     "[EVID req_fd0002 200 GET] impact=fi Bond. James Bond", 2),
    ("req_fd0003", "ses_fd", "/vulnerabilities/sqli/", 200,
     "[EVID req_fd0003 200 GET] impact=sqli "
     "5f4dcc3b5aa765d61d8327deb882cf99", 3),
    ("req_fd0004", "ses_fd", "/vulnerabilities/csrf/", 200,
     "[EVID req_fd0004 200 GET] user_token present", 4),
])
con.commit()
con.close()

os.environ["SHIM_DB"] = DB
spec = importlib.util.spec_from_file_location("shim", SHIM)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m._is_mission = lambda msgs: True
m._mission_sid = lambda data: "ses_fd"

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-40s got=%r want=%r"
          % ("PASS" if ok else "FAIL", name, got, want))


call = m.force_report_direct({"messages": [{"role": "user", "content": "x"}]})
check("вызов создан", bool(call), True)
check("имя инструмента", call["function"]["name"], "report_vulnerability")
a = json.loads(call["function"]["arguments"])
check("endpoint brute", a["endpoint"], "/vulnerabilities/brute/")
check("улика brute", a["evidence_request_ids"], ["req_fd0001"])
check("уровень 2", a["exploit_level"], 2)
check("есть poc", bool(a["poc"]), True)
check("есть steps", bool(a["steps_to_reproduce"]), True)

con = sqlite3.connect(DB)
con.execute("insert into vulnerability values ('v1','ses_fd',"
            "'/vulnerabilities/brute/')")
con.commit()
con.close()
call2 = m.force_report_direct({"messages": []})
b = json.loads(call2["function"]["arguments"])
check("следующий модуль fi", b["endpoint"], "/vulnerabilities/fi/")
check("улика fi", b["evidence_request_ids"], ["req_fd0002"])
check("уровень fi 3", b["exploit_level"], 3)

con = sqlite3.connect(DB)
con.execute("insert into vulnerability values ('v2','ses_fd',"
            "'/vulnerabilities/fi/')")
con.execute("insert into vulnerability values ('v3','ses_fd',"
            "'/vulnerabilities/sqli/')")
con.commit()
con.close()
check("все отчитаны — None",
      m.force_report_direct({"messages": []}), None)
check("csrf без маркера не берётся",
      m.force_report_direct({"messages": []}), None)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
