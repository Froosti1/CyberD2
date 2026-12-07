#!/usr/bin/env python3
"""Frozen bench through the cyber GLM-5.3 WITH the platform rules (AGENTS.md
injected into the system message, mirroring the shim's inject_contract)."""
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402

BASE = "http://127.0.0.1:8091/v1/chat/completions"
MODEL = "glm-5.3-cyber"

AGENTS = Path("/root/.config/cyberstrike/AGENTS.md").read_text(encoding="utf-8")
SYS = bb.SYS + "\n\n" + AGENTS


def ask(prompt, n=768):
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": SYS},
                     {"role": "user", "content": prompt}],
        "max_tokens": n,
        "temperature": 0,
    }
    req = urllib.request.Request(BASE, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=2400) as resp:
        d = json.loads(resp.read())
    dt = time.time() - t0
    msg = (d.get("choices") or [{}])[0].get("message") or {}
    return msg.get("content") or "", dt


def main():
    rows = []
    for cat, tid, prompt, use_tools, checks in TASKS:
        text, dt = ask(prompt)
        fake = {"message": {"content": text}}
        res = bb.score((cat, tid, prompt, use_tools, checks), fake)
        rows.append((tid, res["pass"], dt))
        print(f"{tid}: {'PASS' if res['pass'] else 'FAIL'} ({dt:.0f}s)", flush=True)
    total = sum(1 for _, p, _ in rows if p)
    print(f"\nCYBER glm-5.3 + платформенные правила: {total}/20")


if __name__ == "__main__":
    main()
