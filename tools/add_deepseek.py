#!/usr/bin/env python3
"""Add the DeepSeek provider to the panel config without touching existing entries."""
import json
import os
import shutil
import time

CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"
KEY_FILE = "/root/.deepseek.key"

key = open(KEY_FILE).read().strip()
assert key.startswith("sk-"), "unexpected key format"

cfg = json.load(open(CFG))
prov = cfg.setdefault("provider", {})

prov["deepseek"] = {
    "name": "DeepSeek",
    "options": {
        "baseURL": "https://api.deepseek.com/v1",
        "apiKey": key,
    },
    "models": {
        "deepseek-chat": {
            "name": "deepseek-chat",
            "tool_call": True,
            "limit": {"context": 128000, "output": 8192},
        },
        "deepseek-reasoner": {
            "name": "deepseek-reasoner",
            "tool_call": True,
            "limit": {"context": 128000, "output": 8192},
        },
    },
}

backup = CFG + "." + time.strftime("%Y%m%d-%H%M%S") + ".bak"
shutil.copy2(CFG, backup)
tmp = CFG + ".new"
with open(tmp, "w", encoding="utf-8") as fh:
    json.dump(cfg, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
os.chmod(tmp, 0o600)
os.replace(tmp, CFG)

print("backup:", backup)
print("providers:", list(cfg["provider"]))
print("default model:", cfg.get("model"))
print("mode:", oct(os.stat(CFG).st_mode & 0o777))
