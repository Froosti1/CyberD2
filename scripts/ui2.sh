#!/bin/bash
B=http://127.0.0.1:4096

echo "=== 1. CREATE SESSION VIA API ==="
curl -s -m 30 -X POST "$B/session" -H 'Content-Type: application/json' \
  -d '{"agent":"cyberstrike"}' -o /tmp/sess.json -w 'http=%{http_code}\n'
python3 - <<'PY'
import json
try:
    d = json.load(open('/tmp/sess.json'))
except Exception as e:
    print("unparsable:", e); raise SystemExit
print("top-level keys:", sorted(d.keys()) if isinstance(d, dict) else type(d))
if isinstance(d, dict):
    sid = d.get("id") or (d.get("session") or {}).get("id")
    print("session id:", sid)
    print("has review at top:", "review" in d)
    if isinstance(d.get("session"), dict):
        print("nested keys:", sorted(d["session"].keys()))
        print("nested has review:", "review" in d["session"])
    print("full:", json.dumps(d, ensure_ascii=False)[:900])
PY

echo
echo "=== 2. LIST ENDPOINT SHAPE ==="
curl -s -m 30 "$B/session" -o /tmp/sesslist.json -w 'http=%{http_code}\n'
python3 - <<'PY'
import json
d = json.load(open('/tmp/sesslist.json'))
items = d if isinstance(d, list) else (d.get("sessions") or d.get("items") or [])
print("count:", len(items))
if items and isinstance(items[0], dict):
    print("item keys:", sorted(items[0].keys()))
    print("first has review:", "review" in items[0])
    no_review = [x.get("id") for x in items if isinstance(x, dict) and "review" not in x]
    print("items WITHOUT review:", len(no_review), [str(i)[:14] for i in no_review[:5]])
PY
