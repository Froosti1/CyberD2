#!/bin/bash
B=https://127.0.0.1:3443
P=$(printf %s 'Ax!2024Cs' | sha256sum | cut -d' ' -f1)
rm -f /tmp/ax.jar
curl -sk -m 30 -c /tmp/ax.jar -D /tmp/axh.txt -o /dev/null -X POST \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"admin@cyberstrike.local\",\"password\":\"$P\",\"remember_me\":true,\"logout_previous\":true}" \
  "$B/api/v1/me/login"
T=$(grep -i '^x-auth:' /tmp/axh.txt | tr -d '\r' | cut -d' ' -f2)
echo "token_len=${#T}"
G() { curl -sk -m 30 -b /tmp/ax.jar -H "X-Auth: $T" -o /tmp/o.json -w "%{http_code}" "$B$1"; }

echo
echo "=== API spec discovery ==="
for p in /api/v1/openapi.json /api/v1/swagger.json /openapi.json /api/openapi.json /swagger.json; do
  c=$(G $p); s=$(stat -c%s /tmp/o.json 2>/dev/null)
  echo "  $p -> $c ($s bytes)"
  if [ "$c" = "200" ] && [ "$s" -gt 5000 ]; then cp /tmp/o.json /root/ax-spec.json; break; fi
done

if [ -f /root/ax-spec.json ]; then
  echo "--- paths of interest ---"
  python3 - <<'PY'
import json
d = json.load(open('/root/ax-spec.json'))
paths = d.get('paths') or {}
print('total paths:', len(paths))
for p in sorted(paths):
    if any(k in p.lower() for k in ('worker', 'report', 'import', 'export', 'scan')):
        methods = ','.join(sorted(m.upper() for m in paths[p] if m != 'parameters'))
        print('  %-8s %s' % (methods, p))
PY
else
  echo "no spec found, probing known endpoints"
  for p in /api/v1/workers /api/v1/report_templates /api/v1/reports /api/v1/scans/import /api/v1/import; do
    echo "  $p -> $(G $p) $(head -c 120 /tmp/o.json | tr -d '\n')"
  done
fi

echo
echo "=== workers endpoint detail ==="
c=$(G /api/v1/workers); echo "  GET /api/v1/workers -> $c"; head -c 300 /tmp/o.json; echo

echo
echo "=== report templates ==="
c=$(G /api/v1/report_templates); echo "  GET /api/v1/report_templates -> $c"; head -c 500 /tmp/o.json; echo
