#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_impact4.py — маркеры воздействия для brute, sqli_blind, javascript, weak_id.

Проверяет три слоя:
  1. обёртка улик (evid_curl.impact_of) видит маркер в реальном ответе;
  2. демон спула (evid_spool_daemon.impact_tokens) даёт тот же маркер;
  3. гейт шима (_has_impact / _claim_classes) принимает отчёт с такой уликой
     и не требует маркера там, где класса нет.

Строки-образцы взяты из фактических ответов DVWA high, снятых перед правкой.
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

GATES = os.environ.get("GATES_PATH", "/home/user/gates_5_9_14.py")
fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += 0 if ok else 1
    print("%s %-46s got=%r want=%r" % ("PASS" if ok else "FAIL", name, got, want))


# --- 1. обёртка улик --------------------------------------------------------
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("evid_curl", "/home/user/evid_curl.py")
ec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ec)

BRUTE_OK = "Welcome to the password protected area admin"
BRUTE_FAIL = "Username and/or password incorrect."
BLIND_OK = "User ID exists in the database."
BLIND_MISS = "User ID is MISSING from the database."
JS_OK = "Well done!"
JS_FAIL = "Invalid token, please try again."
WEAK_HDR = ("HTTP/1.1 200 OK\r\nSet-Cookie: dvwaSession="
            "c81e728d9d4c2f636f067f89cc14862c; expires=Sat, 05-Dec-2026 "
            "11:32:28 GMT; Max-Age=3600; path=/vulnerabilities/weak_id/\r\n")
WEAK_BODY = "dvwaSession each time the button is clicked."

check("brute ok", "brute" in ec.impact_of(BRUTE_OK), True)
check("brute fail", "brute" in ec.impact_of(BRUTE_FAIL), False)
check("blind ok", "blind" in ec.impact_of(BLIND_OK), True)
check("blind miss", "blind" in ec.impact_of(BLIND_MISS), False)
check("javascript ok", "javascript" in ec.impact_of(JS_OK), True)
check("javascript fail", "javascript" in ec.impact_of(JS_FAIL), False)
check("weak_id header", "weak_id" in ec.impact_of(WEAK_HDR), True)
check("weak_id body text", "weak_id" in ec.impact_of(WEAK_BODY), False)

# --- 2. демон спула ---------------------------------------------------------
spec2 = importlib.util.spec_from_file_location(
    "evid_spool_daemon", "/home/user/evid_spool_daemon.py")
dm = importlib.util.module_from_spec(spec2)
try:
    spec2.loader.exec_module(dm)
except SystemExit:
    pass

check("daemon brute", "impact=brute" in dm.impact_tokens(BRUTE_OK), True)
check("daemon javascript", "impact=javascript" in dm.impact_tokens(JS_OK), True)
check("daemon weak_id", "impact=weak_id" in dm.impact_tokens(WEAK_HDR), True)
check("daemon blind", "impact=blind" in dm.impact_tokens(BLIND_OK), True)

# --- 3. гейт шима -----------------------------------------------------------
DB = "/tmp/test_impact4.db"
if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text primary key, session_id text, "
            "normalized_path text, response_status int, processed_response text)")
con.execute("create table vulnerability (id text, session_id text)")
con.commit()
con.close()


def _is_mission(msgs):
    return any(isinstance(m, dict) and m.get("role") == "user" and
               str(m.get("content", "")).startswith("Миссия") for m in msgs)


ns = {"json": json, "os": os, "re": re, "sqlite3": sqlite3,
      "subprocess": subprocess, "time": time, "SHIM_GUARD": "SHIM_GUARD",
      "_is_mission": _is_mission,
      "_guard_cmd": lambda code, arg=None: "printf 'SHIM_GUARD=%s\\n' >&2; exit 1" % code,
      "_policy_log": lambda *a: None,
      "_session_key": lambda msgs: "k"}
os.environ["SHIM_DB"] = DB
exec(compile(open(GATES, encoding="utf-8").read(), GATES, "exec"), ns)

check("gate brute marker", ns["_has_impact"]("brute", "impact=brute"), True)
check("gate brute raw text", ns["_has_impact"](
    "brute", "welcome to the password protected area admin"), True)
check("gate javascript", ns["_has_impact"]("javascript", "impact=javascript"), True)
check("gate weak_id", ns["_has_impact"](
    "weak_id", "set-cookie: dvwasession=c81e728d9d4c2f636f067f89cc14862c"), True)
check("gate blind", ns["_has_impact"]("blind", "impact=blind"), True)

# Заявка на XSS с упоминанием JavaScript не должна требовать javascript-маркера.
xss = {"title": "Хранимый XSS в гостевой книге",
       "description": "Payload исполняется как JavaScript в браузере.",
       "poc": "curl 'http://h/vulnerabilities/xss_s/'",
       "endpoint": "/vulnerabilities/xss_s/"}
claims, _ = ns["_claim_classes"](xss)
check("xss не тянет javascript", "javascript" in claims, False)

brute = {"title": "Подбор пароля без блокировки",
         "description": "Модуль Brute Force принимает попытки без задержки.",
         "poc": "curl 'http://h/vulnerabilities/brute/?username=admin'",
         "endpoint": "/vulnerabilities/brute/"}
claims, _ = ns["_claim_classes"](brute)
check("brute класс", "brute" in claims, True)

js = {"title": "Вычислимый токен вместо секретной фразы",
      "description": "Проверка выполняется на клиенте.",
      "poc": "curl 'http://h/vulnerabilities/javascript/'",
      "endpoint": "/vulnerabilities/javascript/"}
claims, _ = ns["_claim_classes"](js)
check("javascript класс", "javascript" in claims, True)

wk = {"title": "Предсказуемый идентификатор сессии",
      "description": "md5 от счётчика.",
      "poc": "curl 'http://h/vulnerabilities/weak_id/'",
      "endpoint": "/vulnerabilities/weak_id/"}
claims, _ = ns["_claim_classes"](wk)
check("weak_id класс", "weak_id" in claims, True)

print("FAILS: %d" % fails)
sys.exit(0 if fails == 0 else 1)
