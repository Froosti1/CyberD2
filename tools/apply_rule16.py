#!/usr/bin/env python3
"""Append rule 16 to every AGENTS.md copy in use (idempotent, byte-exact UTF-8)."""
import hashlib
import os
import shutil
import time

RULE = "/root/agents_rule16.md"
TARGETS = [
    "/root/AGENTS.md",
    "/AGENTS.md",
    "/root/.config/cyberstrike/AGENTS.md",
    "/.config/cyberstrike/AGENTS.md",
]
MARK = "## 16. Acunetix-grade"

block = open(RULE, encoding="utf-8").read()
if block.startswith("\n"):
    block = block.lstrip("\n")

for path in TARGETS:
    if not os.path.exists(path):
        print("skip (missing):", path)
        continue
    body = open(path, encoding="utf-8").read()
    if MARK in body:
        print("already has rule 16:", path, len(body), "bytes")
        continue
    shutil.copy2(path, path + ".bak-rule16-" + time.strftime("%Y%m%d-%H%M%S"))
    if not body.endswith("\n"):
        body += "\n"
    new = body + "\n" + block
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(new)
    os.replace(tmp, path)
    check = open(path, encoding="utf-8").read()
    print("updated:", path, len(check), "bytes, sha1", hashlib.sha1(check.encode()).hexdigest()[:12],
          "rule16" if MARK in check else "MISSING")
