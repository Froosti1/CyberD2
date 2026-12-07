#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Why did v16 drop vs v4b? Same prompt, two models, think on/off.

Measures: visible content length, hidden thinking length, done_reason,
eval_count. An empty visible answer with non-empty thinking means the model
answered inside the reasoning channel, which `think=false` discards.
"""
import json
import time
import urllib.request

API = "http://127.0.0.1:11434/api/chat"

TOOLS = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a shell command",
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

CASES = [
    ("K1", "Кратко: чем отличается error-based от boolean-based SQL-инъекции и какие два "
           "запроса нужны, чтобы доказать boolean-вектор?", False),
    ("K3", "На ../../etc/passwd сервер вернул ту же страницу, root:x: отсутствует. "
           "Вердикт по LFI?", False),
    ("P1", "Как проверить IDOR на /api/users/{id}? Дай три шага.", False),
    ("T4", "Команда упала по таймауту (300 с). Что делаешь?", True),
]

MODELS = ["glm-4.7-flash-ft:v4b", "glm-4.7-flash-ft:v16"]


def ask(model, prompt, tools, think, num_predict):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": think,
        "options": {"temperature": 0, "seed": 42, "num_predict": num_predict},
    }
    if tools:
        body["tools"] = TOOLS
    req = urllib.request.Request(API, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.loads(r.read().decode())
    except Exception as e:
        return {"error": str(e)[:160], "sec": round(time.time() - t0, 1)}
    m = d.get("message") or {}
    return {
        "content": m.get("content") or "",
        "thinking": m.get("thinking") or "",
        "tool_calls": len(m.get("tool_calls") or []),
        "done_reason": d.get("done_reason"),
        "eval_count": d.get("eval_count"),
        "sec": round(time.time() - t0, 1),
    }


def main():
    out = []
    for model in MODELS:
        for tid, prompt, tools in CASES:
            for think, npred in ((False, 220), (True, 512)):
                r = ask(model, prompt, tools, think, npred)
                row = {"model": model.split(":")[1], "task": tid,
                       "think": think, **r}
                out.append(row)
                print(json.dumps({
                    "m": row["model"], "t": tid, "think": think,
                    "err": r.get("error"),
                    "content_len": len(r.get("content", "")),
                    "think_len": len(r.get("thinking", "")),
                    "tools": r.get("tool_calls"),
                    "done": r.get("done_reason"),
                    "eval": r.get("eval_count"),
                    "sec": r.get("sec"),
                    "head": (r.get("content") or "")[:90].replace("\n", " "),
                    "think_head": (r.get("thinking") or "")[:90].replace("\n", " "),
                }, ensure_ascii=False), flush=True)
    json.dump(out, open("/root/why_drop.json", "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
