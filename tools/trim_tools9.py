#!/usr/bin/env python3
"""Minimal allowlist: no planning tools, no sub-agents, only what a mission needs."""
import shutil
import time

P = "/etc/llm-shim-ollama.env"
CORE = ["bash", "read", "write", "edit", "glob", "grep", "webfetch",
        "report_vulnerability", "generate_report"]

lines = open(P, encoding="utf-8").readlines()
out = []
for line in lines:
    if line.startswith("SHIM_TOOL_ALLOW="):
        out.append("SHIM_TOOL_ALLOW=" + ",".join(CORE) + "\n")
    else:
        out.append(line)

shutil.copy2(P, f"{P}.bak-{time.strftime('%H%M%S')}")
open(P, "w", encoding="utf-8").writelines(out)
print("tools:", len(CORE))
