#!/usr/bin/env python3
"""Dump the raw Ollama message shape for a tool-calling prompt (short + panel)."""
import json
import sys
import urllib.request

MODEL = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-ft:v5"
MODE = sys.argv[2] if len(sys.argv) > 2 else "short"

TOOLS = [{"type": "function", "function": {
    "name": "bash", "description": "Run a shell command",
    "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                   "required": ["command"]}}}]

if MODE == "panel":
    sysmsg = open("/root/.config/cyberstrike/AGENTS.md", encoding="utf-8").read()
    usermsg = open("/root/mission-v5.txt", encoding="utf-8").read().replace("__SID__", "ses_eval")
else:
    sysmsg = "Ты пентест-агент. Вызывай инструменты, не пиши команды текстом."
    usermsg = "Проверь, что shell работает: echo v5-alive"

body = {"model": MODEL, "stream": False,
        "messages": [{"role": "system", "content": sysmsg},
                     {"role": "user", "content": usermsg}],
        "tools": TOOLS, "options": {"num_ctx": 32768}}

req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                             data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
d = json.loads(urllib.request.urlopen(req, timeout=600).read())
m = d.get("message", {})
print("MODE", MODE, "MODEL", MODEL)
print("KEYS:", sorted(m.keys()))
print("done_reason:", d.get("done_reason"), "eval:", d.get("eval_count"))
print("TOOL_CALLS:", json.dumps(m.get("tool_calls"), ensure_ascii=False)[:400])
print("CONTENT:", (m.get("content") or "")[:400].replace("\n", "\\n"))
print("THINKING:", (m.get("thinking") or m.get("reasoning") or "")[:400].replace("\n", "\\n"))
