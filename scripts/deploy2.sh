#!/bin/bash
# Retry SSH until usable, then patch /opt/cyberstrike/web, restore the package copy and restart.
SSH=(ssh -i /home/user/id_ed25519 -o BatchMode=yes -o ConnectTimeout=20
     -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
     root@158.255.3.242)

REMOTE='
set -e
python3 /root/patch_web.py
echo "=== restore package copy ==="
cp -f /root/backup/ui-patch-20261117-110625/index.html /usr/lib/node_modules/@cyberstrike-io/cyberstrike/web/index.html
rm -f /usr/lib/node_modules/@cyberstrike-io/cyberstrike/web/assets/index-p1-9831bd3f.js
grep -o "assets/index-[^\"]*\.js" /usr/lib/node_modules/@cyberstrike-io/cyberstrike/web/index.html
echo "=== restart ==="
systemctl restart cyberstrike
sleep 6
systemctl is-active cyberstrike
grep -o "assets/index-[^\"]*\.js" /opt/cyberstrike/web/index.html
echo "=== asset check ==="
A=$(grep -o "index-p1-[a-z0-9]*\.js" /opt/cyberstrike/web/index.html)
curl -s -o /dev/null -w "asset=%{http_code} type=%{content_type} size=%{size_download}\n" "http://127.0.0.1:4096/assets/$A"
'

for i in $(seq 1 25); do
  out=$("${SSH[@]}" 'echo READY' 2>&1)
  if echo "$out" | grep -q READY; then
    echo "=== connected on attempt $i ==="
    "${SSH[@]}" "$REMOTE" 2>&1
    exit 0
  fi
  echo "attempt $i blocked"
  sleep 15
done
echo SSH_NEVER_CAME_UP
exit 1
