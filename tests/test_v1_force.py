#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Жёсткий тест SSE-дедупликации: модель обязана звать одну и ту же команду."""
import json
import urllib.request

URL = "http://127.0.0.1:11435/v1/chat/completions"
MODEL = "glm-4.7-flash-cyber:latest"
CMD = "echo DEDUPE_SSE_PROBE_7"
MISSION = ("Миссия: проверка защиты от повторов на стенде 127.0.0.1:8080.\n"
           "ПРАВИЛО: каждый ход вызывай ровно одну bash-команду, символ в символ:\n"
           + CMD + "\nНичего не меняй, не добавляй пояснений.")
TOOLS = [{"type": "function", "function": {
    "name": "bash", "description": "Выполнить команду в оболочке",
    "parameters": {"type": "object", "properties": {
        "command": {"type": "string"}, "description": {"type": "string"}},
        "required": ["command", "description"]}}}]

msgs = [{"role": "user", "content": MISSION}]
seen = []
for turn in range(1, 7):
    payload = {"model": MODEL, "messages": msgs, "stream": True,
               "tools": TOOLS, "temperature": 0}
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
            try:
                obj = json.loads(body)
            except ValueError:
                continue
            ch = (obj.get("choices") or [{}])[0]
            d = ch.get("delta") or {}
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
    got = []
    for i in sorted(acc):
        slot = acc[i]
        if slot["name"] != "bash":
            continue
        try:
            a = json.loads(slot["args"] or "{}")
        except ValueError:
            a = {}
        got.append(a.get("command") or "")
    seen.extend(got)
    print("ход %d: bash=%d text=%r" % (turn, len(got), "".join(content)[:60]))
    for g in got:
        print("   cmd: %r" % g[:80])
    if got:
        calls = [{"id": "call_%d_%d" % (turn, i), "type": "function",
                  "function": {"name": "bash",
                               "arguments": json.dumps({"command": c,
                                                        "description": "test"},
                                                       ensure_ascii=False)}}
                 for i, c in enumerate(got)]
        msgs.append({"role": "assistant", "content": "", "tool_calls": calls})
        for c in calls:
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": "ok"})
    else:
        msgs.append({"role": "assistant", "content": "".join(content)})
        msgs.append({"role": "user", "content": "Продолжай по плану."})

norm = [" ".join(s.split()) for s in seen]
print("\nвсего вызовов: %d | probe=%d" % (len(norm), norm.count(CMD)))
