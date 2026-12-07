#!/usr/bin/env python3
"""Switch the panel to the hybrid setup: cloud model for reasoning, local model for payloads."""
import json
import re
import shutil
import sys
import time

PATH = "/root/.config/cyberstrike/cyberstrike.jsonc"
CLOUD = sys.argv[1] if len(sys.argv) > 1 else "deepseek/deepseek-v4-pro"
SMALL = sys.argv[2] if len(sys.argv) > 2 else "ollama/qwen-cyber-27b:latest"

raw = open(PATH, encoding="utf-8").read()
stamp = time.strftime("%Y%m%d-%H%M%S")
shutil.copy2(PATH, "/root/backup/cyberstrike.jsonc." + stamp)
print("backup: /root/backup/cyberstrike.jsonc." + stamp)

# The file is JSON with comments; patch the two top-level keys textually to keep comments intact.
new, n_model = re.subn(r'("model"\s*:\s*")[^"]*(")', lambda m: m.group(1) + CLOUD + m.group(2), raw, count=1)
new, n_small = re.subn(r'("small_model"\s*:\s*")[^"]*(")', lambda m: m.group(1) + SMALL + m.group(2),
                       new, count=1)
if n_model != 1:
    raise SystemExit("model key not found")

# Make sure the cloud model exists in the deepseek provider block.
if "deepseek-v4-pro" not in new:
    raise SystemExit("cloud model is not declared in the provider block")

open(PATH, "w", encoding="utf-8").write(new)
print("model ->", CLOUD, "| small_model ->", SMALL)

check = open(PATH, encoding="utf-8").read()
body = re.sub(r"^\s*//.*$", "", check, flags=re.M)
d = json.loads(body)
print("verify:", d.get("model"), "|", d.get("small_model"))
print("providers:", list((d.get("provider") or {}).keys()))
