#!/usr/bin/env python3
"""Inspect the local LLM MCP bridge and check how the local model answers via /v1."""
import json
import re
import urllib.error
import urllib.request

print("=== /opt/localmcp/server.py")
try:
    src = open("/opt/localmcp/server.py", encoding="utf-8").read()
    print("bytes:", len(src))
    for m in re.finditer(r'name=[\"\']([a-z_]+)[\"\']', src):
        print("tool:", m.group(1))
    for line in src.splitlines():
        if "MODEL" in line or "11434" in line or "ollama" in line.lower():
            print("cfg:", line.strip()[:140])
except Exception as exc:
    print("error:", str(exc)[:200])

print("=== local model via /v1, think off")
payload = {"model": "qwen-cyber-27b:latest",
           "messages": [{"role": "user", "content": "Reply with one word: READY"}],
           "max_tokens": 64, "stream": False,
           "chat_template_kwargs": {"enable_thinking": False}}
req = urllib.request.Request("http://127.0.0.1:11435/v1/chat/completions",
                             data=json.dumps(payload).encode(),
                             headers={"Content-Type": "application/json"}, method="POST")
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read().decode())
    msg = (d.get("choices") or [{}])[0].get("message", {})
    print("content:", repr((msg.get("content") or "")[:80]))
    print("reasoning:", repr((msg.get("reasoning_content") or "")[:80]))
    print("usage:", d.get("usage"))
except Exception as exc:
    print("error:", str(exc)[:200])

print("=== same via /api/chat with think=false")
body = {"model": "qwen-cyber-27b:latest",
        "messages": [{"role": "user", "content": "Reply with one word: READY"}],
        "stream": False, "think": False, "options": {"num_predict": 32}}
req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                             data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"}, method="POST")
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read().decode())
    print("content:", repr(((d.get("message") or {}).get("content") or "")[:80]))
    print("done_reason:", d.get("done_reason"))
except Exception as exc:
    print("error:", str(exc)[:200])
