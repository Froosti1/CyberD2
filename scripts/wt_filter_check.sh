#!/bin/bash
PDF=/root/engagements/wondertech.ua/acunetix/report-c3404c20-2a80-4929-8a86-ea37d14f2ba4.pdf
echo "--- PDF ---"
echo -n "header : "; head -c 8 "$PDF"; echo
echo -n "size   : "; stat -c%s "$PDF"; echo
echo -n "pages  : "; strings "$PDF" | grep -c '/Type /Page[^s]' || true

echo
echo "--- does the API honour target_id filtering? ---"
cd /root && timeout 150 python3 - <<'PY'
import sys, collections
sys.path.insert(0, "/opt/axmcp")
import server

TID = "48e4d40e-3c21-4af5-af39-3746f85d0e7c"
c, d = server.ax_api("/api/v1/vulnerabilities?l=100&target_id=%s" % TID)
v = d.get("vulnerabilities") or []
hosts = collections.Counter((x.get("affects_url") or "").split("/")[2] for x in v)
print("http=%s findings=%d hosts=%s" % (c, len(v), dict(hosts)))
pg = d.get("pagination") or {}
print("next_cursor:", d.get("next_cursor") or pg.get("next_cursor"))

c2, d2 = server.ax_api("/api/v1/vulnerabilities?l=100")
print("no filter: findings=%d hosts=%s" % (
    len(d2.get("vulnerabilities") or []),
    dict(collections.Counter((x.get("affects_url") or "").split("/")[2]
                             for x in (d2.get("vulnerabilities") or [])))))
PY
