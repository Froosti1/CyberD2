#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Приёмка: 302 считается попыткой, застрявший модуль не блокирует остальные."""
import importlib.util
import os
import sqlite3
import sys

DB = "/tmp/t_cover.db"
if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text, session_id text, "
            "normalized_path text, response_status int, "
            "processed_response text, time_created int)")
rows = []
for i, m in enumerate(["brute", "exec", "csrf", "fi", "upload", "sqli",
                       "sqli_blind", "xss_r", "xss_s", "csp", "weak_id"]):
    rows.append(("r%d" % i, "ses_c", "/vulnerabilities/%s/" % m, 200, "", i))
# xss_d на high штатно отдаёт 302
rows.append(("rx", "ses_c", "/vulnerabilities/xss_d/", 302, "", 20))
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


check("302 засчитан как попытка",
      "xss_d" in m._attempted_modules("ses_c"), True)
check("xss_d не в списке недостающих",
      "xss_d" in [x for x in m.COVER_ORDER
                  if x not in m._attempted_modules("ses_c")], False)

call = m._cover_call("ses_c")
name = call["function"]["arguments"] if call else ""
check("следующий модуль — javascript",
      "javascript" in name or "COVER_NEXT" not in name, True)
check("это не xss_d", "xss_d" in name, False)

# исчерпание попыток: 4 запроса на javascript
for _ in range(m.COVER_MODULE_MAX):
    m._cover_call("ses_c")
check("после лимита гейт молчит", m._cover_call("ses_c"), None)
check("лимит на модуль соблюдён",
      m._COVER_NUDGE["ses_c"].get("javascript"), m.COVER_MODULE_MAX)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
