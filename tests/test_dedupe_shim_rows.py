#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка автоочистки: строка шима уходит, отчёт модели остаётся."""
import importlib.util
import os
import sqlite3
import sys

DB = "/tmp/t_dd.db"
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
rows = [
    ("vul_shim", "ses_x", "/vulnerabilities/exec/", "high",
     "Внедрение команд ОС (DVWA exec)",
     "Поле ping подставляет ввод. Подтверждено уликой req_1 (impact=uid)."),
    ("vul_model", "ses_x", "/vulnerabilities/exec", "high",
     "Command injection via pipe",
     "Параметр ip передаётся в командную строку без экранирования."),
    ("vul_shim2", "ses_x", "/vulnerabilities/fi/", "high",
     "Локальное включение файла (DVWA fi)",
     "Параметр page. Подтверждено уликой req_2 (impact=lfi)."),
]
for vid, sid, ep, sev, title, desc in rows:
    con.execute("insert into vulnerability (id, session_id, endpoint, severity,"
                " title, description, position, status) values"
                " (?,?,?,?,?,?,?,'draft')",
                (vid, sid, ep, sev, title, desc, len(vid)))
con.execute("insert into vulnerability (id, session_id, endpoint, severity,"
            " title, description, position, status)"
            " values ('vul_other','ses_y','/vulnerabilities/exec/','high',"
            " 't','model text',1,'draft')")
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
    print("%s %-44s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


n = m._dedupe_shim_rows("ses_x")
check("удалена одна строка шима", n, 1)

con = sqlite3.connect(DB)
ids = [r[0] for r in con.execute(
    "select id from vulnerability where session_id='ses_x' order by id")]
other = con.execute("select count(*) from vulnerability"
                    " where session_id='ses_y'").fetchone()[0]
con.close()
check("отчёт модели остался", "vul_model" in ids, True)
check("дубль шима удалён", "vul_shim" in ids, False)
check("fi шима не тронут", "vul_shim2" in ids, True)
check("чужая сессия не тронута", other, 1)
check("повторный вызов ничего не делает", m._dedupe_shim_rows("ses_x"), 0)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
