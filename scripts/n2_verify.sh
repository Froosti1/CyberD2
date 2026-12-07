#!/bin/bash
PW=$(grep '^password=' /root/panel-password.txt | cut -d= -f2)
echo "=== SERVICE"
systemctl is-active cyberstrike; curl -s -m 8 -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:4096/global/health
echo "=== ASSET ON DISK"
A=/opt/cyberstrike/web/assets/index-mL8Al8Zw.js
ls -l "$A"
grep -c 'I()?.review?.mode' "$A"
grep -c 'i()?.project' "$A"
echo "remaining i().project: $(grep -o 'i().project' "$A" | wc -l)"
echo "=== SERVED"
curl -sk -u "cyberstrike:$PASS" -o /tmp/served.js -w "http=%{http_code} bytes=%{size_download}\n" https://127.0.0.1:8773/assets/index-mL8Al8Wo.js 2>/dev/null || true
curl -sk -u "cyberstrike:$PW" -o /tmp/served.js -w "served http=%{http_code} bytes=%{size_download}\n" https://127.0.0.1:8773/assets/index-mL8Al8Zw.js
grep -c 'I()?.review?.mode' /tmp/served.js
echo "=== INDEX"
curl -sk -u "cyberstrike:$PW" https://127.0.0.1:8773/ | grep -o 'assets/index-[A-Za-z0-9_-]*\.js' | head -2
echo "=== PAGES"
for p in / /new-session; do
  curl -sk -u "cyberstrike:$PW" -o /dev/null -w "$p -> %{http_code}\n" "https://127.0.0.1:8773$p"
done
echo "=== API"
curl -s -m 8 -u "cyberstrike:$PW" http://127.0.0.1:4096/config 2>/dev/null | head -c 200
echo
