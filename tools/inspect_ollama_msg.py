#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Что реально возвращает Ollama: content, thinking или оба."""
import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from probe12 import CASES  # noqa: E402

prompt = [p for cid, _cls, p in CASES if cid == "C1"][0]
payload = {
    "model": "glm-4.7-flash-cyber:latest",
    "messages": [{"role": "system", "content": bb.SYS},
                 {"role": "user", "content": prompt + "\n\n<!-- ref check-1 -->"}],
    "stream": False,
    "tools": bb.TOOLS,
    "options": {"temperature": 0, "seed": 42, "num_predict": 256},
}
req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                             data=json.dumps(payload, ensure_ascii=False).encode(),
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=600) as r:
    d = json.loads(r.read())
msg = d.get("message") or {}
print("keys:", sorted(msg.keys()))
for k in ("content", "thinking", "reasoning", "reasoning_content"):
    v = msg.get(k)
    print("%-18s %s %r" % (k, len(v or ""), (v or "")[:200]))
print("done_reason:", d.get("done_reason"), "eval_count:", d.get("eval_count"))
