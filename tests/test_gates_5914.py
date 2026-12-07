import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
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


DB = "/tmp/test_gate.db"
if os.path.exists(DB):
    os.unlink(DB)
con = sqlite3.connect(DB)
con.execute("create table request (id text primary key, session_id text, "
            "normalized_path text, response_status int, processed_response text)")
con.execute("create table vulnerability (id text, session_id text)")
con.execute("create table session (id text primary key)")
con.execute("insert into session values ('ses_test'),('ses_file'),('ses_old')")
con.execute("insert into request values ('req_d','ses_file','/vulnerabilities/exec',200,"
            "'[Status: 200] impact=uid')")
con.execute("insert into request values ('req_a','ses_test','/index.php',200,'')")
con.execute("insert into request (id, session_id, normalized_path, "
            "response_status, processed_response) values "
            "('req_old','ses_old','/x',200,'impact=uid')")
con.execute("insert into request values ('req_b','ses_test','/vulnerabilities/exec',200," 
            "'[Status: 200, Type: text/html, Size: 1.0 KB] impact=uid')")
con.execute("insert into request values ('req_c','ses_test','/vulnerabilities/upload',200," 
            "'[Status: 200, Type: text/html, Size: 1.0 KB] impact=upload')")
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
assert ns["SHIM_DB"] == DB, ns["SHIM_DB"]

MISSION = [{"role": "system", "content": "x"},
           {"role": "user", "content": "Миссия: аудит"}]
MSG_REQ_FOR_SHAPE = MISSION + [{"role": "tool",
                               "content": "[EVID req_b 200 POST]"}]


def call(cmd):
    return {"function": {"name": "bash",
                         "arguments": json.dumps({"command": cmd})}}


def blocked(tc, key):
    a = (tc.get("function") or {}).get("arguments") or ""
    return key in a


print("=== ФОРМА ОТЧЁТА ===")
BAD = {"function": {"name": "report_vulnerability",
                   "arguments": '{"title":"X","description":"a.</endpoint":"/vulnerabilities/xss_s.php","evidence_request_ids":["req_b"]}'}}
s1 = ns["gate_report_shape"]([BAD], {"messages": MSG_REQ_FOR_SHAPE})[0]
print("битый json ->", blocked(s1, "BAD_JSON"),
      "PASS" if blocked(s1, "BAD_JSON") else "FAIL")
NOEP = {"function": {"name": "report_vulnerability",
                     "arguments": json.dumps({"title": "X", "poc": "p",
                                              "description": "d",
                                              "evidence_request_ids": ["req_b"]})}}
s2 = ns["gate_report_shape"]([NOEP], {"messages": MSG_REQ_FOR_SHAPE})[0]
print("нет endpoint ->", blocked(s2, "NO_ENDPOINT"),
      "PASS" if blocked(s2, "NO_ENDPOINT") else "FAIL")
FOREIGN = {"function": {"name": "report_vulnerability",
                        "arguments": json.dumps({"title": "X", "poc": "p",
                                                 "endpoint": "/vulnerabilities/exec/",
                                                 "description": "d",
                                                 "evidence_request_ids": ["req_old"]})}}
s3 = ns["gate_report_shape"]([FOREIGN], {"messages": MSG_REQ_FOR_SHAPE})[0]
print("чужая улика ->", blocked(s3, "EVIDENCE_FOREIGN"),
      "PASS" if blocked(s3, "EVIDENCE_FOREIGN") else "FAIL")
OK = {"function": {"name": "report_vulnerability",
                   "arguments": json.dumps({"title": "X", "poc": "p",
                                            "endpoint": "/vulnerabilities/exec/",
                                            "description": "d",
                                            "evidence_request_ids": ["req_b"]})}}
s4 = ns["gate_report_shape"]([OK], {"messages": MSG_REQ_FOR_SHAPE})[0]
print("корректный отчёт ->", not blocked(s4, "SHIM_GUARD"),
      "PASS" if not blocked(s4, "SHIM_GUARD") else "FAIL")


CASES = [
    # (команда, ожидается ли блокировка синтаксиса)
    ("""curl -s --data-binary id='1' UNION SELECT user,password FROM users-- '-' 'http://x/'""", False),
    ("""printf '%s\\n%s' id='1'\\nUNION SELECT x-- '-' Submit""", False),
    ("""id=''\\'' AND SELECT IF(password=''\\''5f4dcc3b'\\'',''\\''SLEEP(0.01)'',NULL) && curl -s http://x/""", True),
    ("""curl -s http://194.247.183.45:8081/index.php | grep -o Logout""", False),
    ("""curl -s --cookie 'dvwaSession=abc' --data-binary "id=1" """, True),
    ("""id="1' AND 1=1" && curl -s --cookie "x=1" --data-binary "$id" """, False),
    ("""curl -s -b /tmp/c.txt 'http://x/vulnerabilities/brute/?username=admin' """, False),
    ("""python3 /root/evid_curl.py -s 'http://x/' """, False),
    ("""curl -s -b /tmp/c.txt -b "id=1' AND '1'='1" 'http://x/sqli_blind/' """, False),
    ("""curl -s --data-binary @- 'http://x/' <<< "$(printf '%s' a)" """, False),
]

print("=== ЭТАП 5: синтаксис / адрес ===")
bad = 0
for cmd, expect in CASES:
    out = ns["gate_bash_syntax"]([call(cmd)], {"messages": MISSION})[0]
    got = blocked(out, "SHIM_GUARD")
    ok = got == expect
    bad += 0 if ok else 1
    print("%-58s blocked=%-5s expect=%-5s %s"
          % (cmd[:56].replace("\n", " "), got, expect, "PASS" if ok else "FAIL"))

print("\n=== ЭТАП 9: форс-регистрация ===")
fc = ns["force_report_call"]({"messages": MISSION, "session_id": "ses_test"})
print("есть улики, нет находки ->", "NEED_REPORT" in json.dumps(fc), "PASS" if fc and "NEED_REPORT" in json.dumps(fc) else "FAIL")
con = sqlite3.connect(DB)
con.execute("insert into vulnerability values ('v1','ses_test')")
con.commit()
con.close()
fc2 = ns["force_report_call"]({"messages": MISSION, "session_id": "ses_test"})
print("находка уже есть ->", fc2 is None, "PASS" if fc2 is None else "FAIL")
fc3 = ns["force_report_call"]({"messages": MISSION, "session_id": "ses_none"})
print("улик нет ->", fc3 is None, "PASS" if fc3 is None else "FAIL")
EMPTY = MISSION + [{"role": "assistant",
                    "content": "Уязвимостей не обнаружено, отчёт не требуется."}]
fc4 = ns["force_report_call"]({"messages": EMPTY, "session_id": "ses_test"})
print("явно ничего не найдено ->", fc4 is None, "PASS" if fc4 is None else "FAIL")
# без req_ id в истории форс не включается: чужая сессия не тронется
fc5 = ns["force_report_call"]({"messages": MISSION})
print("нет привязки к диалогу ->", fc5 is None, "PASS" if fc5 is None else "FAIL")
# req_ id из истории однозначно определяет сессию диалога
MSG_REQ = MISSION + [{"role": "tool",
                      "content": "[EVID req_d 200 POST]\n<html>uid=33(www-data)</html>"}]
fc6 = ns["force_report_call"]({"messages": MSG_REQ})
print("req_ id из истории ->", "NEED_REPORT" in json.dumps(fc6),
      "PASS" if fc6 and "NEED_REPORT" in json.dumps(fc6) else "FAIL")
# вторая попытка разрешена, третья упирается в лимит
fc7 = ns["force_report_call"]({"messages": MSG_REQ})
print("вторая попытка ->", "NEED_REPORT" in json.dumps(fc7),
      "PASS" if fc7 and "NEED_REPORT" in json.dumps(fc7) else "FAIL")
fc8 = ns["force_report_call"]({"messages": MSG_REQ})
print("лимит 2 ->", fc8 is None, "PASS" if fc8 is None else "FAIL")

print("\n=== ЭТАП 14: маркер воздействия ===")


def report(ids, title, poc, desc, ep="/vulnerabilities/exec/"):
    return {"function": {"name": "report_vulnerability",
                         "arguments": json.dumps(
                             {"title": title, "poc": poc, "description": desc,
                              "endpoint": ep,
                              "evidence_request_ids": ids})}}


# улика req_b содержит impact=uid -> exec проходит
t1 = ns["gate_impact_marker"]([report(["req_b"], "Внедрение команд ОС",
                                      "ip=127.0.0.1|id", "shell")],
                              {"messages": MISSION})[0]
print("exec с impact=uid ->", not blocked(t1, "CLAIM_NO_IMPACT"),
      "PASS" if not blocked(t1, "CLAIM_NO_IMPACT") else "FAIL")
# улика req_a (index.php) без маркера -> блок
t2 = ns["gate_impact_marker"]([report(["req_a"], "Внедрение команд ОС",
                                      "ip=127.0.0.1|id", "shell")],
                              {"messages": MISSION})[0]
print("exec без маркера ->", blocked(t2, "CLAIM_NO_IMPACT"),
      "PASS" if blocked(t2, "CLAIM_NO_IMPACT") else "FAIL")
# upload с impact=upload -> проходит
t3 = ns["gate_impact_marker"]([report(["req_c"], "Загрузка PHP-файла",
                                      "multipart", "исполнение",
                                      ep="/vulnerabilities/upload/")],
                              {"messages": MISSION})[0]
print("upload с маркером ->", not blocked(t3, "CLAIM_NO_IMPACT"),
      "PASS" if not blocked(t3, "CLAIM_NO_IMPACT") else "FAIL")
# xss (не требует серверного маркера) -> не блокируется
t4 = ns["gate_impact_marker"]([report(["req_a"], "Отражённый XSS",
                                      "?name=<script>", "исполнение кода в браузере",
                                      ep="/vulnerabilities/xss_r/")],
                              {"messages": MISSION})[0]
print("xss без маркера ->", not blocked(t4, "CLAIM_NO_IMPACT"),
      "PASS" if not blocked(t4, "CLAIM_NO_IMPACT") else "FAIL")
# заявка на загрузку без маркера в улике -> блок
t5 = ns["gate_impact_marker"]([report(["req_a"], "Загрузка PHP-файла",
                                      "multipart", "upload",
                                      ep="/vulnerabilities/upload/")],
                              {"messages": MISSION})[0]
print("upload без маркера ->", blocked(t5, "CLAIM_NO_IMPACT"),
      "PASS" if blocked(t5, "CLAIM_NO_IMPACT") else "FAIL")
# заявка RCE при улике загрузки без uid -> блок (несовпадение)
t6 = ns["gate_impact_marker"]([report(["req_c"], "RCE через загрузку",
                                      "shell", "command injection")],
                              {"messages": MISSION})[0]
print("rce без uid ->", blocked(t6, "CLAIM_NO_IMPACT"),
      "PASS" if blocked(t6, "CLAIM_NO_IMPACT") else "FAIL")
# загрузка доказана выполнением файла (uid=) -> проходит
t7 = ns["gate_impact_marker"]([report(["req_b"], "Загрузка PHP-файла",
                                      "shell.php.jpg -> ?c=id", "upload",
                                      ep="/vulnerabilities/upload/")],
                              {"messages": MISSION})[0]
print("upload с uid ->", not blocked(t7, "CLAIM_NO_IMPACT"),
      "PASS" if not blocked(t7, "CLAIM_NO_IMPACT") else "FAIL")

print("\nFAILS:", bad)
print("POLICY:", LOG)
