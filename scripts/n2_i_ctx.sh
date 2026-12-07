#!/bin/bash
A=/opt/cyberstrike/web/assets/index-mL8Al8Zw.js
python3 - "$A" <<'PY'
import sys

d = open(sys.argv[1], encoding="utf-8", errors="replace").read()
for pat in ("i().project", "i().status"):
    start = 0
    n = 0
    while n < 3:
        i = d.find(pat, start)
        if i < 0:
            break
        print("==", pat, "at", i)
        print("   ", repr(d[max(0, i - 110):i + 90]))
        start = i + 1
        n += 1
PY
