#!/bin/bash
A=/opt/cyberstrike/web/assets/index-mL8Al8Zw.js
python3 - "$A" <<'PY'
import re
import sys

path = sys.argv[1]
d = open(path, encoding="utf-8", errors="replace").read()
print("size:", len(d))
for pat in ("I().review.mode()", "I().review.file()"):
    i = d.find(pat)
    print("==", pat, "at", i)
    if i >= 0:
        print("   ctx:", repr(d[max(0, i - 100):i + 130]))
print("Ktt count:", d.count("function Ktt("))
m = re.search(r"function Ktt\(\)", d)
print("Ktt pos:", m.start() if m else None)
print("i().project count:", d.count("i().project"))
print("i().status count:", d.count("i().status"))
PY
echo "--- CONFIG DIR"
ls -la /root/.config/cyberstrike/ 2>/dev/null
