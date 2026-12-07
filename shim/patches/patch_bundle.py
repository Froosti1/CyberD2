#!/usr/bin/env python3
"""Patch the panel bundle: null-safe review accessors and session-context reads.

Creates a new asset file and repoints index.html so cached bundles are bypassed.
Backups are written to /root/backup/ui-patch-<ts>/.
"""
import os
import shutil
import time

WEB = "/usr/lib/node_modules/@cyberstrike-io/cyberstrike/web"
SRC = os.path.join(WEB, "assets", "index-x50gLlH2.js")
IDX = os.path.join(WEB, "index.html")
STAMP = time.strftime("%Y%m%d-%H%M%S")


def ktt_body(data):
    start = data.find("function Ktt(){")
    if start < 0:
        raise SystemExit("ABORT: Ktt not found")
    depth = 0
    i = start + len("function Ktt()")
    while i < len(data):
        ch = data[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return start, i + 1
        i += 1
    raise SystemExit("ABORT: Ktt end not found")


def main():
    data = open(SRC, encoding="utf-8").read()
    print("source bytes:", len(data))

    global_patches = [
        ('C=()=>I().review.mode()??"git"', 'C=()=>I()?.review?.mode?.()??"git"'),
        ('A=()=>I().review.file()', 'A=()=>I()?.review?.file?.()'),
    ]
    for old, new in global_patches:
        if data.count(old) != 1:
            raise SystemExit("ABORT: %r count=%d" % (old, data.count(old)))
        data = data.replace(old, new)
        print("global patch:", old[:45])

    start, end = ktt_body(data)
    body = data[start:end]
    scoped = [
        ("i().project", "i()?.project"),
        ("i().status", "i()?.status"),
        ('i().set("project"', 'i()?.set?.("project"'),
    ]
    for old, new in scoped:
        got = body.count(old)
        if got < 1:
            raise SystemExit("ABORT in Ktt: %r not found" % old)
        body = body.replace(old, new)
        print("Ktt patch: %-30s x%d" % (old, got))
    data = data[:start] + body + data[end:]

    import hashlib
    name = "index-p1-%s.js" % hashlib.sha256(data.encode()).hexdigest()[:8]
    dst = os.path.join(WEB, "assets", name)

    backup = "/root/backup/ui-patch-" + STAMP
    os.makedirs(backup, exist_ok=True)
    shutil.copy2(SRC, os.path.join(backup, "index-x50gLlH2.js"))
    shutil.copy2(IDX, os.path.join(backup, "index.html"))

    with open(dst, "w", encoding="utf-8") as fh:
        fh.write(data)
    print("wrote", dst, os.path.getsize(dst))

    html = open(IDX, encoding="utf-8").read()
    if "/assets/index-x50gLlH2.js" not in html:
        raise SystemExit("ABORT: index.html reference changed unexpectedly")
    open(IDX, "w", encoding="utf-8").write(
        html.replace("/assets/index-x50gLlH2.js", "/assets/" + name))
    print("index.html -> /assets/" + name)
    print("backup:", backup)


if __name__ == "__main__":
    main()
