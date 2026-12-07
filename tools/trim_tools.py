#!/usr/bin/env python3
"""Shrink SHIM_TOOL_ALLOW to a core pentest set so the panel prompt stays small
enough for the fine-tuned 30B model to keep native tool-calling behaviour."""
import re
import shutil
import time

P = "/etc/llm-shim-ollama.env"
CORE = [
    "bash", "read", "write", "edit", "glob", "grep", "webfetch", "todowrite",
    "question", "task", "skill", "memory_search", "memory_write", "memory_read",
    "ensure_tools", "cve_lookup", "report_vulnerability", "triage_vulnerability",
    "propose_escalation", "oob_generate", "oob_check", "http_replay",
    "inject_probe", "generate_report", "scope_check",
]

with open(P, encoding="utf-8") as f:
    lines = f.readlines()

out = []
for line in lines:
    if line.startswith("SHIM_TOOL_ALLOW="):
        out.append("SHIM_TOOL_ALLOW=" + ",".join(CORE) + "\n")
    else:
        out.append(line)

backup = f"{P}.bak-{time.strftime('%H%M%S')}"
shutil.copy2(P, backup)
with open(P, "w", encoding="utf-8") as f:
    f.writelines(out)
print("backup:", backup, "tools:", len(CORE))
