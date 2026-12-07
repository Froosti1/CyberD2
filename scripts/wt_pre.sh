#!/bin/bash
echo "=== 1. WONDERTECH VIA WORKING CHANNEL ==="
ls -l /root/wtget.py 2>/dev/null
for i in 1 2 3; do
  OUT=$(timeout 70 python3 /root/wtget.py https://wondertech.ua/ 2>/dev/null | head -c 200)
  if [ -n "$OUT" ]; then echo "  try$i: $(echo "$OUT" | tr -d '\n' | head -c 150)"; break; fi
  echo "  try$i: empty"; sleep 5
done

echo
echo "=== 2. DIRECT CURL (expect Cloudflare block) ==="
curl -s -o /dev/null -m 25 -w '  plain: http=%{http_code} size=%{size_download}\n' https://wondertech.ua/ 2>&1

echo
echo "=== 3. PROXY 9059 ==="
ss -ltn 2>/dev/null | grep 9059 | head -2 || echo "  proxy not listening"

echo
echo "=== 4. ACUNETIX ENGINE ==="
curl -sk -o /dev/null -w '  panel: http=%{http_code}\n' -m 15 https://127.0.0.1:3443/api/v1/me
echo "  wvsc running: $(pgrep -c wvsc)"

echo
echo "=== 5. CYBERSTRIKE ==="
curl -s -o /dev/null -w '  health: %{http_code}\n' -m 8 http://127.0.0.1:4096/health
echo "  mcp tools: $(cd /root && timeout 45 python3 -c "import sys;sys.path.insert(0,'/opt/axmcp');import server;print(len(server.TOOLS))" 2>/dev/null)"
