#!/usr/bin/env python3
"""Keep trivial background tasks (titles, summaries) on the local model to save cloud tokens."""
import json
import os
import shutil
import time

CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"
cfg = json.load(open(CFG))
before = cfg.get("small_model")
cfg["small_model"] = "ollama/qwen-cyber-27b:latest"

backup = CFG + "." + time.strftime("%Y%m%d-%H%M%S") + ".bak"
shutil.copy2(CFG, backup)
tmp = CFG + ".new"
with open(tmp, "w", encoding="utf-8") as fh:
    json.dump(cfg, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
os.chmod(tmp, 0o600)
os.replace(tmp, CFG)
print("small_model: %s -> %s" % (before, cfg["small_model"]))
print("model:", cfg.get("model"))
