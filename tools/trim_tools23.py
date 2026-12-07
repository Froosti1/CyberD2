#!/usr/bin/env python3
"""Allowlist of 23 tools: v4 set minus task/skill (sub-agents derailed missions)."""
import shutil
import time

P = "/etc/llm-shim-ollama.env"
CORE = [
    "bash", "read", "write", "edit", "glob", "grep", "webfetch", "todowrite",
    "question", "memory_search", "memory_write", "memory_read",
    "ensure_tools", "cve_lookup", "report_vulnerability", "triage_vulnerability",
    "propose_escalation", "oob_generate", "oob_check", "http_replay",
    "inject_probe", "generate_report", "scope_check",
]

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
