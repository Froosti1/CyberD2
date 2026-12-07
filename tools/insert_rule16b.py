#!/usr/bin/env python3
"""Insert the lazy-loading subsection into rule 16 of every AGENTS.md (idempotent)."""
import os
import shutil
import time

INSERT_FILE = "/root/rule16_insert.md"
TARGETS = [
    "/root/AGENTS.md",
    "/AGENTS.md",
    "/root/.config/cyberstrike/AGENTS.md",
    "/.config/cyberstrike/AGENTS.md",
]
ANCHOR = "### \u041f\u043e\u0440\u044f\u0434\u043e\u043a \u0440\u0430\u0431\u043e\u0442\u044b"
MARK = "### \u041a\u0430\u043a \u0432\u043a\u043b\u044e\u0447\u0438\u0442\u044c \u0438\u043d\u0441\u0442\u0440\u0443\u043c\u0435\u043d\u0442\u044b \u0432 \u0440\u0430\u0431\u043e\u0442\u0443"

insert = open(INSERT_FILE, encoding="utf-8").read()

for path in TARGETS:
    if not os.path.exists(path):
        print("skip (missing):", path)
        continue
    body = open(path, encoding="utf-8").read()
    if MARK in body:
        print("already inserted:", path, len(body))
        continue
    if ANCHOR not in body:
        print("anchor missing, skipped:", path)
        continue
    shutil.copy2(path, path + ".bak-rule16b-" + time.strftime("%Y%m%d-%H%M%S"))
    body = body.replace(ANCHOR, insert + ANCHOR, 1)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(body)
    os.replace(tmp, path)
    print("updated:", path, os.path.getsize(path), "bytes")
