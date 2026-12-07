#!/usr/bin/env python3
"""Стенд gate_fresh_args: 7 кейсов без запуска шима."""
import json
import re

BLOCK = open("/home/user/fresh_args_block.py", encoding="utf-8").read()

LOG = []


def _is_mission(msgs):
    return True


def _guard_cmd(code, arg=None):
    return "printf 'SHIM_GUARD=%s:%%s\\n' '%s' >&2; exit 1" % (code, arg)


def _policy_log(tag, detail):
    LOG.append((tag, detail))


ns = {"re": re, "json": json, "_is_mission": _is_mission,
      "_guard_cmd": _guard_cmd, "_policy_log": _policy_log}
exec(compile(BLOCK, "block", "exec"), ns)
gate = ns["gate_fresh_args"]

REAL = "358567c1c3d2208360277c5b38bef2d3"
FAKE = "d0f4e8a94862354371234567abcdef01"
OLD = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

msgs = [
    {"role": "system", "content": "MISSION"},
    {"role": "tool", "content": "Set-Cookie: dvwaSession=%s; Domain=..." % OLD},
    {"role": "assistant", "content": "ok"},
    {"role": "tool", "content": "<input type='hidden' name='user_token' value='%s' />" % REAL},
]


def run(name, cmd, expect_block, key="bash"):
    if key == "bash":
        tc = {"function": {"name": "bash",
                           "arguments": json.dumps({"command": cmd})}}
    else:
        tc = {"function": {"name": key, "arguments": json.dumps(cmd)}}
    out = gate([tc], {"messages": msgs})[0]
    fn = out["function"]
    blocked = "STALE_ARG" in (fn.get("arguments") or "")
    ok = blocked == expect_block
    print("%-42s blocked=%-5s expected=%-5s %s"
          % (name, blocked, expect_block, "PASS" if ok else "FAIL"))
    if blocked:
        print("    ->", fn["arguments"][:120])
    return ok


all_ok = True
all_ok &= run("1 значение из вывода", "curl -d 'user_token=%s&x=1' http://t/" % REAL, False)
all_ok &= run("2 выдуманный 32-hex", "curl -d 'user_token=%s' http://t/" % FAKE, True)
all_ok &= run("3 значение из раннего вывода", "curl -b 'dvwaSession=%s' http://t/" % OLD, False)
all_ok &= run("4 sqli payload + page", "curl -b \"id=1' AND '1'='1\" 'http://t/?page=file:///x'", False)
all_ok &= run("5 report_vulnerability не тронут",
              {"evidence_request_ids": ["req_x"], "title": "t"}, False,
              key="report_vulnerability")
all_ok &= run("6 выдуманный PHPSESSID", "curl -b 'PHPSESSID=%s' http://t/" % FAKE, True)
all_ok &= run("7 grep извлекает сам",
              "curl -s http://t/login.php | grep -oP \"user_token' value='\\K[a-f0-9]+\"",
              False)
all_ok &= run("8 user_token=\\$VAR (подстановка)", "curl -d \"user_token=$TOK\" http://t/", False)

print("RESULT:", "ALL_PASS" if all_ok else "FAIL")
print("policy_log:", LOG)
raise SystemExit(0 if all_ok else 1)
