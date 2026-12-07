#!/bin/bash
# Fetch the ollama release with 16 parallel connections (single-stream stalls at ~29 MB).
set -u
exec >> /root/ollama-aria.log 2>&1
echo "=== START $(date -Is)"

export DEBIAN_FRONTEND=noninteractive
command -v aria2c >/dev/null 2>&1 || apt-get install -y --no-install-recommends aria2 2>&1 | tail -3
command -v aria2c && aria2c --version | head -1

pkill -f "curl -fL --retry 5 --retry-delay 5 --connect-timeout 30 -o /tmp/ollama.tar.zst" 2>/dev/null
rm -f /tmp/ollama.tar.zst /tmp/ollama.tar.zst.aria2

URL="https://github.com/ollama/ollama/releases/download/v0.40.16/ollama-linux-amd64.tar.zst"
echo "--- aria2c"
aria2c -x16 -s16 -k 1M --file-allocation=none --console-log-level=warn \
       --summary-interval=20 --max-tries=5 --retry-wait=5 \
       -d /tmp -o ollama.tar.zst "$URL"
echo "aria_rc=$?"
ls -lh /tmp/ollama.tar.zst

echo "--- checksum"
timeout 60 curl -fsSL "https://github.com/ollama/ollama/releases/download/v0.40.16/sha256sum.txt" -o /tmp/sums.txt 2>/dev/null
want=$(grep "ollama-linux-amd64.tar.zst" /tmp/sums.txt 2>/dev/null | awk '{print $1}' | head -1)
got=$(sha256sum /tmp/ollama.tar.zst | awk '{print $1}')
echo "want=$want"; echo "got =$got"
if [ -n "$want" ] && [ "$want" != "$got" ]; then
  echo "CHECKSUM MISMATCH - aborting"
  exit 1
fi
echo "checksum OK"

echo "--- stop service and extract"
systemctl stop ollama 2>/dev/null
tar --use-compress-program=unzstd -xf /tmp/ollama.tar.zst -C /usr/local
echo "extract_rc=$?"
ls -l /usr/local/bin/ollama
du -sh /usr/local/lib/ollama
ls /usr/local/lib/ollama | head -8

echo "--- restart"
systemctl start ollama
sleep 10
systemctl is-active ollama
curl -s -m 8 http://127.0.0.1:11434/api/version; echo

echo "--- GPU discovery"
journalctl -u ollama --since "-2min" --no-pager 2>&1 | grep -i -E "inference compute|library=cuda|discovering available" | tail -8

echo "=== DONE $(date -Is)"
touch /root/ollama-aria.done
