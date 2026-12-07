#!/usr/bin/env python3
"""Final stand state: point AGENTS.md model table at the shipped model, drop
temporary helpers created during the training night."""
import os
import subprocess

A = "/root/.config/cyberstrike/AGENTS.md"
OLD = "`glm-4.5-air:q4km-73k`"
NEW = "`glm-4.7-flash-ft:v4c`"

with open(A, encoding="utf-8") as f:
    src = f.read()
if OLD in src:
    src = src.replace(OLD, NEW)
    with open(A, "w", encoding="utf-8") as f:
        f.write(src)
    print("AGENTS.md: model table updated")
else:
    print("AGENTS.md: nothing to replace (already current)")

for p in ("/root/trim_tools12.py", "/root/mission-step1.txt", "/root/watch_children.sh", "/root/cleanup_v3.sh"):
    if os.path.exists(p):
        os.remove(p)
        print("removed", p)

print("allowlist:", subprocess.run(
    "grep -o 'SHIM_TOOL_ALLOW=[^ ]*' /etc/llm-shim-ollama.env | tr ',' '\\n' | wc -l",
    shell=True, capture_output=True, text=True).stdout.strip())
print("default model:", subprocess.run(
    "grep -m1 '\"model\"' /root/.config/cyberstrike/cyberstrike.jsonc",
    shell=True, capture_output=True, text=True).stdout.strip())
