#!/bin/bash
# Establish a persistent SSH control socket, then deploy the web patch over it.
SOCK=/tmp/cm242
OPTS=(-i /home/user/id_ed25519 -o BatchMode=yes -o ConnectTimeout=20
      -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ControlMaster=auto -o ControlPath=$SOCK -o ControlPersist=900)

# 1) bring the master up
for i in $(seq 1 25); do
  if ssh "${OPTS[@]}" -fN root@158.255.3.242 2>/dev/null && [ -S "$SOCK" ]; then
    echo "=== control master up (attempt $i) ==="
    break
  fi
  echo "master attempt $i failed"
  sleep 12
done
if [ ! -S "$SOCK" ]; then echo NO_MASTER; exit 1; fi

run() { ssh "${OPTS[@]}" root@158.255.3.242 "$1" 2>&1; }

run 'echo CONN_OK; uptime'
run 'python3 /root/patch_web.py'
run 'cp -f /root/backup/ui-patch-20261117-110625/index.html /usr/lib/node_modules/@cyberstrike-io/cyberstrike/web/index.html; rm -f /usr/lib/node_modules/@cyberstrike-io/cyberstrike/web/assets/index-p1-9831bd3f.js; echo package_restored'
run 'systemctl restart cyberstrike; sleep 6; systemctl is-active cyberstrike'
run 'grep -o "assets/index-[^\"]*\.js" /opt/cyberstrike/web/index.html'
run 'A=$(grep -o "index-p1-[a-z0-9]*\.js" /opt/cyberstrike/web/index.html); curl -s -o /dev/null -w "asset=%{http_code} type=%{content_type} size=%{size_download}\n" "http://127.0.0.1:4096/assets/$A"; curl -s http://127.0.0.1:4096/ | grep -o "assets/index-[^\"]*\.js"'
