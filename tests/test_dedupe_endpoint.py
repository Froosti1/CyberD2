#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка: отчёт модели и запись шима по одному модулю не дублируются."""
import importlib.util
import os
import sqlite3
import sys

DB = "/tmp/t_dedupe.db"
if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("""create table vulnerability (id text, session_id text,
 message_id text, severity text, title text, description text, cwe_id text,
 file text, line_start int, line_end int, recommendation text, status text,
 position int, time_created int, time_updated int, poc text,
 steps_to_reproduce text, business_impact text, endpoint text,
 attack_vector text, duplicate_of text, cvss text, reference_urls text,
 evidence_request_ids text, source_agent text, candidate text,
 aggregate_key text, affected_endpoints text, escalation_examined int)""")
# модель уже зарегистрировала exec без хвостового слэша
con.execute("insert into vulnerability (id, session_id, endpoint, severity,"
            " title, position, status) values"
            " ('vul_model','ses_d','/vulnerabilities/exec','high',"
            " 'Command injection in exec','1','draft')")
con.commit()
con.close()

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.SHIM_DB = DB
m._policy_log = lambda *a, **k: None

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-42s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


vid = m._sql_register_vuln("ses_d", "exec", "req_1", "impact=uid uid=33(www-data)",
                           "t", "CWE-78", "high", "9.8", "d", 2)
check("вернулся id модели", vid, "vul_model")

con = sqlite3.connect(DB)
n = con.execute("select count(*) from vulnerability where session_id='ses_d'").fetchone()[0]
con.close()
check("дубля нет", n, 1)

vid2 = m._sql_register_vuln("ses_d", "fi", "req_2", "impact=lfi Bond. James Bond",
                            "t", "CWE-98", "high", "8.8", "d", 2)
con = sqlite3.connect(DB)
n2 = con.execute("select count(*) from vulnerability where session_id='ses_d'").fetchone()[0]
ep = con.execute("select endpoint from vulnerability where id=?", (vid2,)).fetchone()[0]
con.close()
check("новый модуль записан", n2, 2)
check("endpoint с слэшем", ep, "/vulnerabilities/fi/")

vid3 = m._sql_register_vuln("ses_d", "fi", "req_3", "impact=lfi Bond. James Bond",
                            "t", "CWE-98", "high", "8.8", "d", 2)
check("повтор вернул тот же id", vid3, vid2)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
