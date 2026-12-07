#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Приёмка turn_end_hook: регистрация без покрытия 13/13 и идемпотентность."""
import importlib.util
import os
import sqlite3
import sys

DB = "/tmp/t_turnhook.db"
SHIM = "/opt/llm-shim/llm_shim.py"

if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text, session_id text, "
            "normalized_path text, response_status int, "
            "processed_response text, time_created int)")
con.execute("""create table vulnerability (id text, session_id text,
 message_id text, severity text, title text, description text, cwe_id text,
 file text, line_start int, line_end int, recommendation text, status text,
 position int, time_created int, time_updated int, poc text,
 steps_to_reproduce text, business_impact text, endpoint text,
 attack_vector text, duplicate_of text, cvss text, reference_urls text,
 evidence_request_ids text, source_agent text, candidate text,
 aggregate_key text, affected_endpoints text, escalation_examined int)""")
rows = [
    ("req_h1", "ses_h", "/vulnerabilities/brute/", 200,
     "[EVID req_h1 200 GET] impact=brute Welcome to the password "
     "protected area admin", 1),
    ("req_h2", "ses_h", "/vulnerabilities/fi/", 200,
     "[EVID req_h2 200 GET] impact=lfi Bond. James Bond", 2),
    ("req_h3", "ses_h", "/vulnerabilities/sqli/", 200,
     "[EVID req_h3 200 GET] impact=hash "
     "5f4dcc3b5aa765d61d8327deb882cf99", 3),
    ("req_h4", "ses_h", "/vulnerabilities/xss_r/", 200,
     "[EVID req_h4 200 GET] impact=xss <img src=x onerror=alert(1)>", 4),
    ("req_h5", "ses_h", "/vulnerabilities/csrf/", 200,
     "[EVID req_h5 200 GET] user_token present", 5),
    ("req_h6", "ses_h2", "/vulnerabilities/exec/", 404,
     "[EVID req_h6 404 GET] not found", 6),
]
con.executemany("insert into request values (?,?,?,?,?,?)", rows)
con.commit()
con.close()

spec = importlib.util.spec_from_file_location("shim", SHIM)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.SHIM_DB = DB
m._is_mission = lambda msgs: True
m._mission_sid = lambda d: "ses_h"

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-44s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


n1 = m.turn_end_hook({"messages": [{"role": "user", "content": "x"}]})
check("первый хук: записано 4 модуля", n1, 4)

con = sqlite3.connect(DB)
rows = con.execute("select endpoint, severity from vulnerability "
                   "where session_id='ses_h' order by endpoint").fetchall()
con.close()
check("csrf без маркера не записан",
      any("csrf" in (r[0] or "") for r in rows), False)
check("записан brute", any(r[0] == "/vulnerabilities/brute/" for r in rows), True)
check("записан fi", any(r[0] == "/vulnerabilities/fi/" for r in rows), True)
check("записан sqli", any(r[0] == "/vulnerabilities/sqli/" for r in rows), True)
check("записан xss_r", any(r[0] == "/vulnerabilities/xss_r/" for r in rows), True)
check("severity brute=medium",
      [r[1] for r in rows if r[0] == "/vulnerabilities/brute/"][0], "medium")
check("severity sqli=high",
      [r[1] for r in rows if r[0] == "/vulnerabilities/sqli/"][0], "high")

n2 = m.turn_end_hook({"messages": []})
check("повторный хук: дубликатов нет", n2, 0)

con = sqlite3.connect(DB)
total = con.execute("select count(*) from vulnerability").fetchone()[0]
con.close()
check("всего записей в базе", total, 4)

m._mission_sid = lambda d: "ses_h2"
check("сессия без маркеров: ноль", m.turn_end_hook({"messages": []}), 0)

m._mission_sid = lambda d: None
check("нет sid: ноль", m.turn_end_hook({"messages": []}), 0)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
