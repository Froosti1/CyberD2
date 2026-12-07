#!/usr/bin/env python3
"""Second stage: make every I() (session view) read inside the session shell null-safe."""
import shutil
import time

SRC = "/opt/cyberstrike/web/assets/index-x50gLlH2.js"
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
    data = open(SRC, encoding="utf-8").read()
    if 'C=()=>I()?.review?.mode?.()??"git"' not in data:
        raise SystemExit("ABORT: first-stage patch is missing")
    shutil.copy2(SRC, "/root/backup/index-x50gLlH2.js." + STAMP + ".stage1")

    start, end = ktt_body(data)
    body = data[start:end]
    got = body.count("I().")
    print("I(). occurrences in Ktt:", got)
    if got < 5:
        raise SystemExit("ABORT: unexpected occurrence count")
    body = body.replace("I().", "I()?.")
    data = data[:start] + body + data[end:]
    open(SRC, "w", encoding="utf-8").write(data)
    check = open(SRC, encoding="utf-8").read()
    s2, e2 = ktt_body(check)
    print("written", SRC, "remaining I(). :", check[s2:e2].count("I()."))


if __name__ == "__main__":
    main()
