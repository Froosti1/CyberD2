#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Приёмка: параллельная регистрация одного модуля даёт одну строку."""
import importlib.util
import os
import sqlite3
import sys
import threading

DB = "/tmp/t_lock.db"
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
con.commit()
con.close()

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.SHIM_DB = DB
m._policy_log = lambda *a, **k: None

results = []


def worker(i):
    v = m._sql_register_vuln("ses_r", "upload", "req_%d" % i,
                             "impact=upload dvwa_upload_ok", "t", "CWE-434",
                             "high", "9.8", "d", 3)
    results.append(v)


threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
for t in threads:
    t.start()
for t in threads:
    t.join()

con = sqlite3.connect(DB)
n = con.execute("select count(*) from vulnerability where session_id='ses_r'"
                ).fetchone()[0]
con.close()

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-44s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


check("12 потоков -> одна строка", n, 1)
check("все получили один id", len(set(x for x in results if x)), 1)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
