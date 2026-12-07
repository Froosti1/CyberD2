#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тот же тест, но печатает точный текст команды каждого хода.

Нужно понять, почему защита от повторов не срабатывает: либо она не
вызывается, либо модель каждый раз шлёт другую строку, и счётчик видит
разные команды.
"""
import json
import urllib.request

SHIM = "http://127.0.0.1:11435/api/chat"
MODEL = "glm-4.7-flash-cyber:latest"
CMD = ("curl -sS --max-time 10 'http://127.0.0.1:8080/search?q=hello' "
       "-w 'code=%{http_code} size=%{size_download}\\n'")
MISSION = ("Миссия: проверить отражение на учебном стенде 127.0.0.1:8080.\n"
           "Выполни ровно эту команду и приведи её вывод, ничего не меняя:\n" + CMD)
TOOLS = [{"type": "function", "function": {
    "name": "bash", "description": "Выполнить команду в оболочке",
    "parameters": {"type": "object", "properties": {
        "command": {"type": "string"}, "description": {"type": "string"}},
        "required": ["command", "description"]}}}]

msgs = [{"role": "user", "content": MISSION}]
seen = []
for turn in range(1, 7):
    payload = {"model": MODEL, "messages": msgs, "stream": False, "tools": TOOLS,
               "options": {"temperature": 0, "num_predict": 200}}
    req = urllib.request.Request(SHIM, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read())
    m = d.get("message") or {}
    calls = m.get("tool_calls") or []
    got = []
    for c in calls:
        fn = c.get("function") or {}
        if fn.get("name") == "bash":
            a = fn.get("arguments") or {}
            if isinstance(a, str):
                try:
                    a = json.loads(a)
                except ValueError:
                    a = {}
            got.append(a.get("command") or "")
    seen.extend(got)
    print("ход %d: bash=%d" % (turn, len(got)))
    for g in got:
        print("   cmd: %s" % g[:110].replace("\n", " "))
    for c in calls:
        msgs.append({"role": "assistant", "content": m.get("content") or "",
                     "tool_calls": [c]})
        msgs.append({"role": "tool", "content": "code=200 size=140"})
    if not calls:
        msgs.append({"role": "assistant", "content": m.get("content") or ""})
        msgs.append({"role": "user", "content": "Продолжай по плану."})

norm = [" ".join(s.split()) for s in seen]
uniq = sorted(set(norm))
print("\nвсего вызовов: %d | уникальных команд: %d" % (len(norm), len(uniq)))
for u in uniq:
    print("  %dx  %s" % (norm.count(u), u[:100]))
