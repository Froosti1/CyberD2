#!/bin/bash
echo "===== JOURNAL"
journalctl -u cyberstrike -n 40 --no-pager 2>&1 | tail -30
echo "===== MANUAL RUN (10s)"
timeout 10 env HOME=/root CYBERSTRIKE_WEB_DIR=/opt/cyberstrike/web \
  /usr/lib/node_modules/@cyberstrike-io/cyberstrike/bin/cyberstrike web --port 4097 --hostname 127.0.0.1 --no-open --print-logs 2>&1 | tail -25
echo "===== EXIT=$?"
echo "===== PKG"
cat /usr/lib/node_modules/@cyberstrike-io/cyberstrike/package.json | head -20
echo "===== BIN"
ls -l /usr/bin/cyberstrike; file /usr/lib/node_modules/@cyberstrike-io/cyberstrike/bin/cyberstrike 2>/dev/null || head -3 /usr/lib/node_modules/@cyberstrike-io/cyberstrike/bin/cyberstrike
