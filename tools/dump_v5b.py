#!/usr/bin/env python3
"""Inspect the thinking channel: does the model emit <tool_call> there?"""
import json
import sys
import urllib.request

MODEL = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-ft:v5"
THINK = (sys.argv[2] if len(sys.argv) > 2 else "0") == "1"

TOOLS = [{"type": "function", "function": {
    "name": "bash", "description": "Run a shell command",
    "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                   "required": ["command"]}}}]

sysmsg = open("/root/.config/cyberstrike/AGENTS.md", encoding="utf-8").read()
usermsg = open("/root/mission-v5.txt", encoding="utf-8").read().replace("__SID__", "ses_eval")

body = {"model": MODEL, "stream": False, "think": THINK,
        "messages": [{"role": "system", "content": sysmsg},
                     {"role": "user", "content": usermsg}],
        "tools": TOOLS, "options": {"num_ctx": 32768}}

req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                             data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
d = json.loads(urllib.request.urlopen(req, timeout=600).read())
m = d.get("message", {})
th = m.get("thinking") or m.get("reasoning") or ""
print(f"THINK={THINK} eval={d.get('eval_count')} tool_calls={json.dumps(m.get('tool_calls'), ensure_ascii=False)[:200]}")
print("THINK_TAIL:", th[-400:].replace("\n", "\\n"))
print("CONTENT:", (m.get("content") or "")[:300].replace("\n", "\\n"))
