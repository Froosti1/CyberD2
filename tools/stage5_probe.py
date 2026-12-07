#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проба 12 кейсов через шим (11435) или напрямую (11434), с nonce.

Nonce обязателен: без него Ollama отдаёт побайтово тот же ответ из кэша, и
повторный замер после патча показал бы старые ответы. Nonce — короткий HTML-
комментарий в конце запроса; смысл вопроса не меняется, кэш промахивается.

  stage5_probe.py <tag> [shim|direct] [runs]
"""
import json
import random
import sys
import time
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb          # noqa: E402
from probe12 import CASES         # noqa: E402

TAG = sys.argv[1] if len(sys.argv) > 1 else "s5"
VIA = sys.argv[2] if len(sys.argv) > 2 else "shim"
RUNS = int(sys.argv[3]) if len(sys.argv) > 3 else 2
NP = int(sys.argv[4]) if len(sys.argv) > 4 else 1024
BASE = {"shim": "http://127.0.0.1:11435/api/chat",
        "direct": "http://127.0.0.1:11434/api/chat"}[VIA]
MODEL = "glm-4.7-flash-cyber:latest"


def ask(prompt, nonce):
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": bb.SYS},
                     {"role": "user", "content": prompt + "\n\n<!-- ref %s -->" % nonce}],
        "stream": False,
        "tools": bb.TOOLS,
        "options": {"temperature": 0, "seed": 42, "num_predict": NP},
    }
    req = urllib.request.Request(BASE, data=json.dumps(payload, ensure_ascii=False).encode(),
                                 headers={"Content-Type": "application/json"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                d = json.loads(resp.read())
            return (d.get("message") or {}).get("content") or ""
        except Exception:                # noqa: BLE001
            time.sleep(2)
    return ""


out = {"model": MODEL, "via": VIA, "tag": TAG, "num_predict": NP, "cases": []}
t0 = time.time()
for cid, cls, prompt in CASES:
    entry = {"id": cid, "class": cls, "prompt": prompt, "answers": []}
    for r in range(RUNS):
        nonce = "%s-%d-%d" % (TAG, r, random.randint(100000, 999999))
        text = ask(prompt, nonce)
        entry["answers"].append(text)
        print("%s run%d: %d chars" % (cid, r + 1, len(text)), flush=True)
    out["cases"].append(entry)

out["seconds"] = round(time.time() - t0, 1)
path = "/root/evidence/probe12_%s.json" % TAG
json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", path, "%.0f s" % out["seconds"])
