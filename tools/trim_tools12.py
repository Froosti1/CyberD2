#!/usr/bin/env python3
"""Minimal 12-tool allowlist: keeps the panel prompt small enough for the
fine-tuned model to stay inside one context window."""
import shutil
import time

P = "/etc/llm-shim-ollama.env"
CORE = [
    "bash", "read", "write", "edit", "glob", "grep", "webfetch", "todowrite",
    "question", "report_vulnerability", "scope_check", "generate_report",
]

with open(P, encoding="utf-8") as f:
    lines = f.readlines()

out = []
for line in lines:
    if line.startswith("SHIM_TOOL_ALLOW="):
        out.append("SHIM_TOOL_ALLOW=" + ",".join(CORE) + "\n")
    else:
        out.append(line)

shutil.copy2(P, f"{P}.bak-{time.strftime('%H%M%S')}")
with open(P, "w", encoding="utf-8") as f:
    f.writelines(out)
print("tools:", len(CORE))
