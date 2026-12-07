#!/usr/bin/env python3
"""Offline verification of the axmcp server: protocol, playbooks, knowledge base."""
import json
import re
import subprocess
import sys

import yaml

SERVER = "/opt/axmcp/server.py"
PLAYBOOKS = "/opt/axmcp/playbooks/all.yaml"
EXPERIENCE = "/opt/axmcp/experience.json"

fails = 0


def check(name, ok, detail=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + (" :: " + detail if detail else ""))
    if not ok:
        fails += 1


docs = [d for d in yaml.safe_load_all(open(PLAYBOOKS, encoding="utf-8")) if d]
check("yaml parse", len(docs) >= 10, "docs=%d" % len(docs))
ids = [d.get("id") for d in docs]
check("yaml unique ids", len(ids) == len(set(ids)), ",".join(x for x in ids if ids.count(x) > 1))
for d in docs:
    ok = isinstance(d.get("steps"), list) and d["steps"] and all("run" in s for s in d["steps"])
    if not ok:
        check("playbook shape " + str(d.get("id")), False)
check("playbook shapes", True, "checked %d" % len(docs))

raw_exp = open(EXPERIENCE, encoding="utf-8").read()
exp = json.loads(raw_exp)
check("experience entries", len(exp) >= 10, "n=%d" % len(exp))
cyr = len(re.findall(r"[\u0400-\u04ff]", raw_exp))
check("cyrillic storage", cyr > 200 and "\ufffd" not in raw_exp, "cyr=%d" % cyr)

requests = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                "clientInfo": {"name": "verify", "version": "1"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "playbook_list", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
     "params": {"name": "technique_search", "arguments": {"query": "mssql blind boolean", "limit": 1}}},
    {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
     "params": {"name": "playbook_run", "arguments": {"id": "sqli-blind-boolean", "dry_run": True,
                                                      "vars": {"target": "http://example.com/x", "param": "id",
                                                                               "cond_true": "1=1", "cond_false": "1=2"}}}},
    {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
     "params": {"name": "exploit_save", "arguments": {"host": "_selftest", "name": "smoke", "language": "bash",
                                                      "code": "#!/bin/bash\necho smoke\n",
                                                      "summary": "selftest", "repro": "bash poc_smoke.sh"}}},
    {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "acunetix_status", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "nope", "arguments": {}}},
]
payload = "".join(json.dumps(r) + "\n" for r in requests).encode()

proc = subprocess.run([sys.executable, SERVER], input=payload, capture_output=True, timeout=180)
answers = {}
for line in proc.stdout.decode("utf-8", "replace").splitlines():
    line = line.strip()
    if not line:
        continue
    try:
        msg = json.loads(line)
    except Exception:
        continue
    answers[msg.get("id")] = msg

check("initialize", answers.get(1, {}).get("result", {}).get("serverInfo", {}).get("name") == "axmcp")
tools = answers.get(2, {}).get("result", {}).get("tools") or []
check("tools/list", len(tools) >= 13, "tools=%d" % len(tools))
names = [t["name"] for t in tools]
for expected in ("acunetix_status", "acunetix_scan_start", "playbook_run", "technique_search", "exploit_save"):
    check("tool present " + expected, expected in names)


def text_of(msg_id):
    return ((answers.get(msg_id, {}).get("result") or {}).get("content") or [{}])[0].get("text", "")


check("playbook_list content", "playbooks: %d" % len(docs) in text_of(3), text_of(3)[:120].replace("\n", " "))
check("technique_search content", "SQLi" in text_of(4), text_of(4)[:120].replace("\n", " "))
check("playbook_run dry-run", "dry-run" in text_of(5) and "/tmp/pb_true.html" in text_of(5),
      text_of(5)[:200].replace("\n", " "))
check("exploit_save", "EXPLOIT-INDEX.md" in text_of(6), text_of(6)[:200].replace("\n", " "))
check("acunetix_status graceful", "http   : 200" in text_of(7), text_of(7)[:160].replace("\n", " "))
check("unknown tool error", "unknown tool" in text_of(8), text_of(8)[:120])

server_err = proc.stderr.decode("utf-8", "replace")
check("no traceback", "Traceback" not in server_err, server_err.strip().splitlines()[-1][:200] if server_err.strip() else "")
print("errors_in_stderr=%d rc=%s" % (len([l for l in server_err.splitlines() if l.strip()]), proc.returncode))
print("RESULT:", "ok" if fails == 0 else "%d failures" % fails)
sys.exit(1 if fails else 0)
