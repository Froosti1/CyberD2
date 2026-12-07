#!/usr/bin/env python3
"""P0: raise output budget, pin default model, keep JSON valid."""
import json
import shutil
import sys
import time

P = "/root/.config/cyberstrike/cyberstrike.jsonc"
raw = open(P, encoding="utf-8").read()

backup = "%s.bak-p0-%s" % (P, time.strftime("%Y%m%d-%H%M%S"))
shutil.copy2(P, backup)
print("backup:", backup)

n_out = raw.count('"output": 2048')
raw = raw.replace('"output": 2048', '"output": 8192')
print("output 2048 -> 8192:", n_out)

if '"model"' not in raw:
    marker = '"$schema": "https://cyberstrike.io/config.json",'
    if marker not in raw:
        sys.exit("FATAL: schema line not found")
    raw = raw.replace(
        marker,
        marker + '\n  "model": "ollama-local/glm-4.5-air:q4km-73k",'
        '\n  "small_model": "ollama-local/glm-4.7-flash:latest",',
        1,
    )
    print("defaults added")
else:
    print("defaults already present")

cfg = json.loads(raw)  # fail loudly before writing
open(P, "w", encoding="utf-8").write(raw)

print("model:", cfg.get("model"), "| small_model:", cfg.get("small_model"))
for pid, prov in (cfg.get("provider") or {}).items():
    for mid, mv in (prov.get("models") or {}).items():
        print("  %-10s %-26s %s" % (pid, mid, mv.get("limit")))
print("ok")
