#!/usr/bin/env python3
"""Register the local-LLM bridge and switch the default model to the cloud orchestrator."""
import json
import os
import shutil
import time

CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"
cfg = json.load(open(CFG))

cfg.setdefault("mcp", {})["localllm"] = {
    "type": "local",
    "command": ["python3", "/opt/localmcp/server.py"],
    "enabled": True,
    "timeout": 300000,
}

before = cfg.get("model")
cfg["model"] = "deepseek/deepseek-chat"

backup = CFG + "." + time.strftime("%Y%m%d-%H%M%S") + ".bak"
shutil.copy2(CFG, backup)
tmp = CFG + ".new"
with open(tmp, "w", encoding="utf-8") as fh:
    json.dump(cfg, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
os.chmod(tmp, 0o600)
os.replace(tmp, CFG)

print("backup:", backup)
print("default model: %s -> %s" % (before, cfg["model"]))
print("mcp servers:", list(cfg["mcp"]))
