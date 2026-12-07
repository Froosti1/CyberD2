#!/usr/bin/env python3
"""Harden the CyberStrike panel bundle against undefined session/layout state.

Creates a new hashed asset (so browsers cannot reuse a cached copy) and points
web/index.html at it.  All originals are backed up next to the files.
"""
import hashlib
import os
import shutil
import time

WEB = "/usr/lib/node_modules/@cyberstrike-io/cyberstrike/web"
SRC = os.path.join(WEB, "assets", "index-x50gLlH2.js")
IDX = os.path.join(WEB, "index.html")
STAMP = time.strftime("%Y%m%d-%H%M%S")

PATCHES = [
    # 1) reported crash: hasReview -> mi() -> C() -> I().review.mode()
    ('C=()=>I().review.mode()??"git"', 'C=()=>I()?.review?.mode?.()??"git"', 1),
    ('A=()=>I().review.file()', 'A=()=>I()?.review?.file?.()', 1),
    # 2) new/unsynced directory: session context accessor can be undefined
    ('i().project', 'i()?.project', 5),
    ('i().status', 'i()?.status', 2),
    ('i().set("project"', 'i()?.set?.("project"', 1),
]


def main():
    data = open(SRC, encoding="utf-8").read()
    print("source bytes:", len(data))
    for old, new, expected in PATCHES:
        got = data.count(old)
        if got != expected:
            raise SystemExit("ABORT: %r expected %d, found %d" % (old, expected, got))
        data = data.replace(old, new)
        print("patched %-40s x%d" % (old, got))

    digest = __import__("hashlib").sha256(data.encode()).hexdigest()[:8]
    name = "index-p1-%s.js" % digest
    dst = os.path.join(WEB, "assets", name)

    backup_dir = "/root/backup/ui-patch-" + STAMP
    os.makedirs(backup_dir, exist_ok=True)
    shutil.copy2(SRC, os.path.join(backup_dir, "index-x50gLlH2.js"))
    shutil.copy2(IDX, os.path.join(backup_dir, "index.html"))

    with open(dst, "w", encoding="utf-8") as fh:
        fh.write(data)
    print("wrote", dst, os.path.getsize(dst))

    html = open(IDX, encoding="utf-8").read()
    if "/assets/index-x50gLlH2.js" not in html:
        raise SystemExit("ABORT: index.html does not reference the expected bundle")
    html = html.replace("/assets/index-x50gLlH2.js", "/assets/" + name)
    open(IDX, "w", encoding="utf-8").write(html)
    print("index.html now references /assets/" + name)
    print("backup dir:", backup_dir)


if __name__ == "__main__":
    main()
