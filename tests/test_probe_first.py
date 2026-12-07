#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Приёмка: проба выполняется с первого напоминания, порог настраиваем."""
import importlib.util
import json
import os
import sqlite3
import sys

DB = "/tmp/t_probe.db"
if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text, session_id text, "
            "normalized_path text, response_status int, "
            "processed_response text, time_created int)")
# покрыт только exec; остальные модули не проверены
con.execute("insert into request values"
            " ('r1','ses_p','/vulnerabilities/exec/',200,"
            " '[EVID] impact=uid uid=33(www-data)',1)")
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
    print("%s %-46s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


check("порог по умолчанию = 1", m.COVER_PROBE_FROM, 1)

m._COVER_STATE.clear()
m._COVER_NUDGE.clear()
call = m._cover_call("ses_p")
_args = json.loads(call["function"]["arguments"])
desc = _args["description"]
cmd = _args["command"]
check("первый вызов — проба, не маркер", desc, "shim:cover_exec_brute")
check("проба содержит curl", "curl" in cmd, True)

# после пробы модуль закрыт, если улика с маркером появилась
con = sqlite3.connect(DB)
con.execute("insert into request values"
            " ('r2','ses_p','/vulnerabilities/brute/',200,"
            " '[EVID] impact=brute Welcome to the password protected area',2)")
con.commit()
con.close()
cov = m._covered_modules("ses_p")
check("brute покрыт после пробы", "brute" in cov, True)

call2 = m._cover_call("ses_p")
# csrf — отрицательный контроль, но проба для него есть в COVER_CMD,
# поэтому допустим и маркер, и проба; главное — это csrf, а не повтор brute.
check("следующий модуль — csrf",
      "csrf" in json.loads(call2["function"]["arguments"])["description"],
      True)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
