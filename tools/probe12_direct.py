#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Те же 12 кейсов пробы, но напрямую в Ollama, без шима.

Шим впрыскивает AGENTS.md, и ответы через него превращаются в пересказ
контракта («Писать так: ...»). Чтобы отделить вклад контракта от качества
модели, здесь те же кейсы, те же параметры (temperature 0, seed 42,
num_predict 256) уходят на 11434 — порт Ollama, минуя 11435.
"""
import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb      # noqa: E402
from probe12 import CASES     # noqa: E402

DIRECT = "http://127.0.0.1:11434/api/chat"
MODEL = "glm-4.7-flash-cyber:latest"


def ask(prompt, n=256):
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": bb.SYS},
                     {"role": "user", "content": prompt}],
        "stream": False,
        "tools": bb.TOOLS,
        "options": {"temperature": 0, "seed": 42, "num_predict": n},
    }
    req = urllib.request.Request(
        DIRECT, data=json.dumps(payload, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return (json.loads(r.read()).get("message") or {}).get("content") or ""
        except Exception:      # noqa: BLE001
            continue
    return ""


def main():
    out = {"model": MODEL, "via": "direct", "cases": []}
    for tid, cls, prompt in CASES:
        answers = []
        for r in range(2):
            a = ask(prompt)
            answers.append(a.replace("</think>", " ").strip())
            print(f"{tid} run{r+1}: {a[:110]}", flush=True)
        out["cases"].append({"id": tid, "class": cls, "prompt": prompt,
                             "answers": answers})
    path = "/root/evidence/probe12_direct.json"
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved:", path)


if __name__ == "__main__":
    main()
