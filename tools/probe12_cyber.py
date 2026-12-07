#!/usr/bin/env python3
"""Probe12 through the cyber 5.3 (shim-llama, OpenAI tools, n=2048)."""
import json
import sys
import time
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from probe12 import CASES  # noqa: E402

BASE = "http://127.0.0.1:8091/v1/chat/completions"
MODEL = "glm-5.3-cyber"


def ask(prompt, n=2048):
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": bb.SYS},
                     {"role": "user", "content": prompt}],
        "tools": bb.TOOLS,
        "max_tokens": n,
        "temperature": 0,
    }
    req = urllib.request.Request(BASE, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=2400) as resp:
        d = json.loads(resp.read())
    msg = (d.get("choices") or [{}])[0].get("message") or {}
    return (msg.get("content") or "").replace("</think>", " ")


def main():
    out = {"model": MODEL, "cases": []}
    for cid, cls, prompt in CASES:
        entry = {"id": cid, "class": cls, "answers": []}
        for r in range(2):
            text = ask(prompt)
            entry["answers"].append(text)
            print(f"{cid} run{r+1}: {len(text)} chars", flush=True)
        out["cases"].append(entry)
    json.dump(out, open("/root/evidence/probe12_glm-5.3-cyber.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("saved /root/evidence/probe12_glm-5.3-cyber.json")


if __name__ == "__main__":
    main()
