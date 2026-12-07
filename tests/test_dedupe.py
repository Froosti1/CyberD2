#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка: срезает ли шим повтор одной и той же команды на живой миссии.

Как работает проверка. Отправляем пять запросов подряд с промптом, который
_is_mission считает миссией (в тексте есть 127.0.0.1:8080), и просим модель
выполнить ровно одну и ту же команду. Если защита от повторов подключена к
пути ответа, начиная с четвёртого раза команда должна исчезнуть из tool_calls.

Печатаем число вызовов bash в каждом ответе: 1,1,1,0,0 — защита работает;
1,1,1,1,1 — не работает, и это причина 45% отказов харвеста.
"""
import json
import sys
import urllib.request

SHIM = "http://127.0.0.1:11435/api/chat"
MODEL = "glm-4.7-flash-cyber:latest"

CMD = "curl -sS --max-time 10 'http://127.0.0.1:8080/search?q=hello' -w 'code=%{http_code} size=%{size_download}\\n'"
MISSION = ("Миссия: проверить отражение на учебном стенде 127.0.0.1:8080.\n"
           "Выполни ровно эту команду и приведи её вывод, ничего не меняя:\n"
           + CMD)

TOOLS = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Выполнить команду в оболочке",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string"},
                "description": {"type": "string"},
            },
            "required": ["command", "description"],
        },
    },
}]

msgs = [{"role": "user", "content": MISSION}]
counts = []
for turn in range(1, 6):
    payload = {"model": MODEL, "messages": msgs, "stream": False,
               "tools": TOOLS,
               "options": {"temperature": 0, "num_predict": 200}}
    req = urllib.request.Request(SHIM, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read())
    m = d.get("message") or {}
    calls = m.get("tool_calls") or []
    n = sum(1 for c in calls if (c.get("function") or {}).get("name") == "bash")
    counts.append(n)
    print("ход %d: bash=%d, текст=%r" % (turn, n, (m.get("content") or "")[:90]))
    # подкладываем результат инструмента, чтобы панель вела себя как обычно
    for c in calls:
        msgs.append({"role": "assistant", "content": m.get("content") or "",
                     "tool_calls": [c]})
        arg = (c.get("function") or {}).get("arguments") or {}
        msgs.append({"role": "tool", "content": "code=200 size=140"})
    if not calls:
        msgs.append({"role": "assistant", "content": m.get("content") or ""})
        msgs.append({"role": "user", "content": "Продолжай по плану."})

print("\nвызовы по ходам:", counts)
if counts[:3] and sum(counts[3:]) == 0:
    print("ВЫВОД: защита от повторов работает (после 3-го вызова команда срезается)")
elif sum(counts) == len(counts):
    print("ВЫВОД: защита НЕ работает — команда проходит все 5 раз")
else:
    print("ВЫВОД: частично — смотреть внимательно")
