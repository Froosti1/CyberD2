#!/usr/bin/env python3
"""Register the axmcp MCP server inside cyberstrike.jsonc (idempotent, keeps a backup)."""
import json
import os
import shutil
import sys
import time

CFG = "/root/.config/cyberstrike/cyberstrike.jsonc"

cfg = json.load(open(CFG, encoding="utf-8"))
mcp = cfg.setdefault("mcp", {})
entry = {
    "type": "local",
    "command": ["python3", "/opt/axmcp/server.py"],
    "enabled": True,
    "timeout": 120000,
}
changed = mcp.get("acunetix") != entry
if changed:
    shutil.copy2(CFG, CFG + ".bak-axmcp-" + time.strftime("%Y%m%d-%H%M%S"))
    mcp["acunetix"] = entry
    tmp = CFG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, CFG)
    # verify it parses back
    json.load(open(CFG, encoding="utf-8"))
    print("config updated: mcp.acunetix registered")
else:
    print("config unchanged: mcp.acunetix already registered")

print("mcp keys:", ",".join(sorted(cfg.get("mcp", {}).keys())))
print("model:", cfg.get("model"))
sys.exit(0)
