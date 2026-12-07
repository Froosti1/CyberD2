#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Приёмка: модуль без маркера не считается проверенным, контроли — да."""
import importlib.util
import os
import sqlite3
import sys

DB = "/tmp/t_covm.db"
if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text, session_id text, "
            "normalized_path text, response_status int, "
            "processed_response text, time_created int)")
rows = [
    # exec подтверждён маркером
    ("r1", "ses_m", "/vulnerabilities/exec/", 200,
     "[EVID r1 200 POST] impact=uid uid=33(www-data)", 1),
    # upload — запрос был, но без маркера (неудачная проба)
    ("r2", "ses_m", "/vulnerabilities/upload/", 200,
     "[EVID r2 200 POST] Your image was not uploaded.", 2),
    # csrf — отрицательный контроль, достаточно попытки
    ("r3", "ses_m", "/vulnerabilities/csrf/", 200,
     "[EVID r3 200 GET] user_token present", 3),
    # xss_d — 302, тоже контроль
    ("r4", "ses_m", "/vulnerabilities/xss_d/", 302, "", 4),
]
con.executemany("insert into request values (?,?,?,?,?,?)", rows)
con.commit()
con.close()

spec = importlib.util.spec_from_file_location("shim", "/opt/llm-shim/llm_shim.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.SHIM_DB = DB
m._policy_log = lambda *a, **k: None
m._COVER_STATE.clear()
m._COVER_NUDGE.clear()

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-46s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


cov = m._covered_modules("ses_m")
check("exec покрыт", "exec" in cov, True)
check("upload без маркера не покрыт", "upload" in cov, False)
check("csrf покрыт как контроль", "csrf" in cov, True)
check("xss_d покрыт как контроль", "xss_d" in cov, True)
check("javascript не покрыт", "javascript" in cov, False)

call = m._cover_call("ses_m")
arg = call["function"]["arguments"] if call else ""
check("гейт требует модуль без маркера", "brute" in arg, True)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
