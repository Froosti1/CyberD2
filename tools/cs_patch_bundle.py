#!/usr/bin/env python3
"""Make the CyberStrike panel bundle null-safe, idempotently.

Fixes the crash on "New session":
  TypeError: Cannot read properties of undefined (reading 'review')
caused by I().review.mode() where the session view is undefined.

Usage:
  cs_patch_bundle.py --ensure    patch only if needed, exit 0 if already patched
  cs_patch_bundle.py             force a check with verbose output
Exit codes: 0 patched or already patched, 2 unknown bundle layout, 3 syntax error.
"""
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

WEB = "/opt/cyberstrike/web"
IDX = os.path.join(WEB, "index.html")

MARKER = "I()?.review?.mode"
PAIRS = [
    ('C=()=>I().review.mode()??"git"', 'C=()=>I()?.review?.mode?.()??"git"'),
    ("A=()=>I().review.file()", "A=()=>I()?.review?.file?.()"),
]
GUARDED = [("i().project", "i()?.project"), ("i().status", "i()?.status")]


def say(*a):
    print(*a, flush=True)


def main():
    ensure = "--ensure" in sys.argv

    html = open(IDX, encoding="utf-8").read()
    m = re.search(r"/assets/(index-[A-Za-z0-9_-]+\.js)", html)
    if not m:
        say("FATAL: no bundle reference in index.html")
        return 2
    name = m.group(1)
    path = os.path.join(WEB, "assets", name)
    data = open(path, encoding="utf-8").read()

    if MARKER in data:
        say("already patched: %s (%d bytes)" % (name, len(data)))
        return 0

    stale = sum(data.count(old) for old, _ in PAIRS)
    if stale != len(PAIRS):
        say("FATAL: unexpected bundle layout in %s (patterns found: %d/%d)"
            % (name, stale, len(PAIRS)))
        return 2

    pathlib.Path("/root/backups").mkdir(parents=True, exist_ok=True)
    backup = "/root/backups/%s.%s.orig" % (name, time.strftime("%Y%m%d-%H%M%S"))
    if not any(f.startswith(name) and f.endswith(".orig")
               for f in os.listdir("/root/backups")):
        shutil.copy2(path, backup)
        say("backup:", backup)
    else:
        say("backup already exists for", name)

    for old, new in PAIRS:
        data = data.replace(old, new)
        say("patched accessor:", old[:34])

    for old, new in GUARDED:
        n = data.count(old)
        data = data.replace(old, new)
        say("%-14s guarded %d" % (old, n))

    open(path, "w", encoding="utf-8").write(data)

    tmp = "/tmp/cs-bundle-check.mjs"
    shutil.copy2(path, tmp)
    r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True)
    if r.returncode != 0:
        say("FATAL: syntax error, rolling back")
        shutil.copy2(backup, path)
        return 3
    os.unlink(tmp)

    say("patched %s -> %d bytes, sha256=%s"
        % (name, os.path.getsize(path),
           hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
