#!/usr/bin/env python3
"""Patch index-x50gLlH2.js in place so module identity stays intact for lazy chunks."""
import shutil
import time

WEB = "/opt/cyberstrike/web"
SRC = WEB + "/assets/index-x50gLlH2.js"
IDX = WEB + "/index.html"
STAMP = time.strftime("%Y%m%d-%H%M%S")


def ktt_body(data):
    start = data.find("function Ktt(){")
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
    shutil.copy2(SRC, "/root/backup/index-x50gLlH2.js." + STAMP + ".orig")
    shutil.copy2(IDX, "/root/backup/index.html." + STAMP + ".orig")
    data = open(SRC, encoding="utf-8").read()
    print("source bytes:", len(data))

    for old, new in [
        ('C=()=>I().review.mode()??"git"', 'C=()=>I()?.review?.mode?.()??"git"'),
        ('A=()=>I().review.file()', 'A=()=>I()?.review?.file?.()'),
    ]:
        if data.count(old) != 1:
            raise SystemExit("ABORT: %r count=%d" % (old, data.count(old)))
        data = data.replace(old, new)
        print("global patch:", old[:45])

    start, end = ktt_body(data)
    body = data[start:end]
    for old, new in [
        ("i().project", "i()?.project"),
        ("i().status", "i()?.status"),
        ('i().set("project"', 'i()?.set?.("project"'),
    ]:
        got = body.count(old)
        if got < 1:
            raise SystemExit("ABORT in Ktt: %r not found" % old)
        body = body.replace(old, new)
        print("Ktt patch: %-30s x%d" % (old, got))
    data = data[:start] + body + data[end:]

    open(SRC, "w", encoding="utf-8").write(data)
    print("written", SRC)

    html = open(IDX, encoding="utf-8").read()
    html = html.replace("/assets/index-p1-9831bd3f.js", "/assets/index-x50gLlH2.js")
    open(IDX, "w", encoding="utf-8").write(html)
    print("index.html references index-x50gLlH2.js again")

    import os
    p1 = WEB + "/assets/index-p1-9831bd3f.js"
    if os.path.exists(p1):
        os.remove(p1)
        print("removed stale p1 asset")


if __name__ == "__main__":
    main()
