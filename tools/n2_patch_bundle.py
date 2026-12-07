#!/usr/bin/env python3
"""Patch the canary.23 panel bundle in place: null-safe session-route access.

Fixes "reading 'review'" and the guarded route reads, keeping the asset name unchanged
so lazy chunks keep loading the same module instance.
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


def main():
    html = open(IDX, encoding="utf-8").read()
    m = re.search(r"/assets/(index-[A-Za-z0-9_-]+\.js)", html)
    if not m:
        sys.exit("FATAL: no bundle reference in index.html")
    name = m.group(1)
    path = os.path.join(WEB, "assets", name)
    data = open(path, encoding="utf-8").read()
    print("bundle:", name, len(data), "bytes")

    pathlib.Path("/root/backups").mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = "/root/backups/%s.%s.orig" % (name, stamp)
    shutil.copy2(path, backup)
    print("backup:", backup)

    pairs = [
        ('C=()=>I().review.mode()??"git"', 'C=()=>I()?.review?.mode?.()??"git"'),
        ("A=()=>I().review.file()", "A=()=>I()?.review?.file?.()"),
    ]
    for old, new in pairs:
        n = data.count(old)
        print("%-36s count=%d" % (old[:34], n))
        if n != 1:
            sys.exit("FATAL: unexpected occurrence count, nothing written")
        data = data.replace(old, new)

    for old, new in (("i().project", "i()?.project"), ("i().status", "i()?.status")):
        n = data.count(old)
        data = data.replace(old, new)
        print("%-14s patched %d" % (old, n))

    open(path, "w", encoding="utf-8").write(data)
    print("written", path, os.path.getsize(path))

    tmp = "/tmp/check-bundle.mjs"
    shutil.copy2(path, tmp)
    r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True)
    print("node --check rc=%d" % r.returncode)
    if r.returncode != 0:
        print(r.stderr[:500])
        shutil.copy2(backup, path)
        sys.exit("FATAL: syntax error, rolled back")
    os.unlink(tmp)
    print("sha256:", hashlib.sha256(open(path, "rb").read()).hexdigest()[:16])


if __name__ == "__main__":
    main()
