#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_stage6_curl.py — этап 6: гейт «curl без адреса».

Юнит-кейсы проверяют детектор, e2e-кейсы — что гейт в миссии подменяет
такой вызов маркером CURL_NO_TARGET, но не трогает текст с упоминанием curl.
"""
import json
import os
import re
import sqlite3
import subprocess
import time

LOG = []


def _is_mission(msgs):
    return any(isinstance(m, dict) and m.get("role") == "user" and
               str(m.get("content", "")).startswith("Миссия") for m in msgs)


def _guard_cmd(code, arg=None):
    if arg is None:
        return "printf 'SHIM_GUARD=%s\\n' >&2; exit 1" % code
    return "printf 'SHIM_GUARD=%s:%%s\\n' '%s' >&2; exit 1" % (code, arg)


def _policy_log(tag, detail):
    LOG.append((tag, detail))


def _session_key(msgs):
    return str(len(msgs))


DB = "/tmp/test_stage6.db"
if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text primary key, session_id text, "
            "normalized_path text, response_status int, processed_response text)")
con.execute("create table vulnerability (id text, session_id text)")
con.execute("create table session (id text primary key)")
con.commit()
con.close()

GATES = os.environ.get("GATES_PATH", "/home/user/gates_5_9_14.py")
src = open(GATES, encoding="utf-8").read()
os.environ["SHIM_DB"] = DB
ns = {"json": json, "os": os, "re": re, "sqlite3": sqlite3,
      "subprocess": subprocess, "time": time, "SHIM_GUARD": "SHIM_GUARD",
      "_is_mission": _is_mission, "_guard_cmd": _guard_cmd,
      "_policy_log": _policy_log, "_session_key": _session_key}
exec(compile(src, "gates", "exec"), ns)

UNIT = [
    # (команда, ожидание: True = блокировать как curl без адреса)
    ("curl -s -b /tmp/c.txt", True),
    ("curl --cookie /tmp/c.txt --data-binary 'ip=127.0.0.1|id'", True),
    ("sudo curl -s -o /dev/null -w '%{http_code}'", True),
    ("echo 1 | curl -s", True),
    ("curl -s -b /tmp/c.txt 'http://194.247.183.45:8081/login.php'", False),
    ("curl --url http://host/x", False),
    ("curl -s -K /tmp/cfg", False),
    ("curl -s \"$URL\"", False),
    ("grep -c curl /tmp/notes.txt", False),
    ("echo 'curl -s'", False),
    ("python3 -c 'print(\"curl\")'", False),
    ("T=$(curl -s http://h/); echo $T", False),
    ("wget -qO- http://h/", False),
    ("cat curl.log", False),
]

fails = 0
for cmd, want in UNIT:
    got = ns["_curl_without_target"](cmd)
    ok = got == want
    fails += 0 if ok else 1
    print("%s unit want=%-5s got=%-5s %s" % ("PASS" if ok else "FAIL", want, got, cmd))

MISSION = [{"role": "user", "content": "Миссия: проверить DVWA"}]


def e2e(cmd, expect):
    tc = [{"function": {"name": "bash",
                        "arguments": json.dumps({"command": cmd})}}]
    out = ns["gate_bash_syntax"](tc, {"messages": MISSION})
    got = json.loads(out[0]["function"]["arguments"])["command"]
    ok = (expect in got) if expect else (got == cmd)
    print("%s e2e expect=%r got=%r" % ("PASS" if ok else "FAIL", expect, got[:90]))
    return 0 if ok else 1


fails += e2e("curl -s -b /tmp/c.txt", "CURL_NO_TARGET")
fails += e2e("echo 1 | curl --data 'a=1'", "CURL_NO_TARGET")
fails += e2e("grep -c curl /tmp/notes.txt", None)
fails += e2e("curl -s 'http://194.247.183.45:8081/index.php'", None)
fails += e2e("curl -s 'http://h/?a=1", "SYNTAX")

print("FAILS: %d" % fails)
raise SystemExit(0 if fails == 0 else 1)
