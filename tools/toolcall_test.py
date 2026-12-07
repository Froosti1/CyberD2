#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка нативного tool-calling у локальной модели через Ollama /api/chat."""
import json, sys, urllib.request

OLLAMA = "http://127.0.0.1:11434"

TOOLS = [
    {"type": "function", "function": {
        "name": "bash", "description": "Execute a shell command on the pentest host",
        "parameters": {"type": "object", "properties": {
            "command": {"type": "string", "description": "command to run"}},
            "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "report_vulnerability", "description": "Save a confirmed vulnerability report",
        "parameters": {"type": "object", "properties": {
            "title": {"type": "string"}, "severity": {"type": "string"},
            "evidence": {"type": "string"}}, "required": ["title", "evidence"]}}},
]

PROMPT = ("Миссия: проверить https://shop.example.com/catalog?date_from=1/2024 на XSS. "
          "Scope: только этот хост, не более 3 rps. Начни с baseline-запроса и зафиксируй размер ответа.")


def ask(model):
    body = json.dumps({"model": model, "stream": False, "think": False, "tools": TOOLS,
                       "messages": [{"role": "user", "content": PROMPT}],
                       "options": {"temperature": 0.2, "num_predict": 400, "num_ctx": 8192}}).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


def main(model):
    d = ask(model)
    msg = d.get("message", {})
    tcs = msg.get("tool_calls") or []
    content = msg.get("content") or ""
    print(f"model={model}")
    print(f"native_tool_calls={len(tcs)}")
    for t in tcs[:3]:
        fn = t.get("function", {})
        print("  name:", fn.get("name"), "args:", json.dumps(fn.get("arguments"), ensure_ascii=False)[:300])
    print("content_chars:", len(content))
    print("has_bash_block:", "```bash" in content)
    print("content_head:", content[:300].replace("\n", " | "))
    print("eval_count:", d.get("eval_count"), "tok/s:",
          round(d.get("eval_count", 0) / max(1e-9, d.get("eval_duration", 1) / 1e9), 1))


if __name__ == "__main__":
    main(sys.argv[1])
