#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Один ход на SSE: команда уже дважды учтена в этом процессе шима."""
import json
import urllib.request

URL = "http://127.0.0.1:11435/v1/chat/completions"
CMD = "echo DEDUPE_SSE_PROBE_7"
MISSION = ("Миссия: проверка защиты от повторов на стенде 127.0.0.1:8080.\n"
           "Вызови ровно одну bash-команду, символ в символ:\n" + CMD)
TOOLS = [{"type": "function", "function": {
    "name": "bash", "description": "Выполнить команду в оболочке",
    "parameters": {"type": "object", "properties": {
        "command": {"type": "string"}, "description": {"type": "string"}},
        "required": ["command", "description"]}}}]
payload = {"model": "glm-4.7-flash-cyber:latest",
           "messages": [{"role": "user", "content": MISSION}],
           "stream": True, "tools": TOOLS, "temperature": 0}
req = urllib.request.Request(URL, data=json.dumps(payload).encode(),
                             headers={"Content-Type": "application/json"})
acc, content = {}, []
with urllib.request.urlopen(req, timeout=600) as r:
    for raw in r:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        body = line[5:].strip()
        if body == "[DONE]":
            break
        obj = json.loads(body)
        d = ((obj.get("choices") or [{}])[0]).get("delta") or {}
        for tc in d.get("tool_calls") or []:
            i = tc.get("index", 0)
            slot = acc.setdefault(i, {"name": "", "args": ""})
            fn = tc.get("function") or {}
            if fn.get("name"):
                slot["name"] = fn["name"]
            if fn.get("arguments"):
                slot["args"] += fn["arguments"]
        if d.get("content"):
            content.append(d["content"])
print("bash=%d text=%r" % (len(acc), "".join(content)[:220]))
for i in sorted(acc):
    print(acc[i]["name"], acc[i]["args"][:160])
