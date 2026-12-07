#!/bin/bash
# Capture the three evidence-contract cases with a marker that actually appears
# in the exploit body, so the wrapper ingests the exploit (not the baseline).
set -u
mkdir -p /root/r20_capture
SID=$(python3 /root/new_session.py 4096 "r20cap2" | tail -1)
echo "$SID" > /root/current_sid.txt
echo "SID=$SID"
/root/evid.sh "http://127.0.0.1:8080/search?q=hello" \
  "http://127.0.0.1:8080/search?q=%3Csvg%20onload%3Dalert(1)%3E" "onload" \
  > /root/r20_capture/xss.json 2>&1
/root/evid.sh "http://127.0.0.1:8080/item?id=1" \
  "http://127.0.0.1:8080/item?id=1%27" "1'" \
  > /root/r20_capture/sqli.json 2>&1
/root/evid.sh "http://127.0.0.1:8080/api/user/1" \
  "http://127.0.0.1:8080/api/user/2" "admin" \
  > /root/r20_capture/idor.json 2>&1
for f in xss sqli idor; do
  echo "== $f"
  python3 - "$f" <<'PY'
import json, sys
f = sys.argv[1]
raw = open(f"/root/r20_capture/{f}.json").read()
try:
    d = json.loads(raw)
except Exception:
    print(raw[:300]); raise SystemExit
print(json.dumps({"ids": d.get("ids"), "results": d.get("results")}, ensure_ascii=False))
PY
done
