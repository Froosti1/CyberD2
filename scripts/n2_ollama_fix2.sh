#!/bin/bash
# Install the official ollama tarball (zstd) that ships CUDA runners.
set -u
exec >> /root/ollama-fix2.log 2>&1
echo "=== START $(date -Is)"

URL="https://github.com/ollama/ollama/releases/download/v0.40.16/ollama-linux-amd64.tar.zst"
DEB_FRONTEND=noninteractive
export DEBIAN_FRONTEND

echo "--- ensure zstd"
command -v zstd >/dev/null 2>&1 || apt-get install -y --no-install-recommends zstd 2>&1 | tail -3
command -v zstd && zstd --version 2>&1 | head -1

echo "--- download"
rm -f /tmp/ollama.tar.zst
curl -fL --retry 5 --retry-delay 5 --connect-timeout 30 -o /tmp/ollama.tar.zst "$URL"
echo "download_rc=$?"
ls -lh /tmp/ollama.tar.zst

echo "--- verify checksum against release list"
timeout 60 curl -fsSL "https://github.com/ollama/ollama/releases/download/v0.40.16/sha256sum.txt" -o /tmp/sums.txt 2>/dev/null
want=$(grep "ollama-linux-amd64.tar.zst" /tmp/sums.txt 2>/dev/null | awk '{print $1}' | head -1)
got=$(sha256sum /tmp/ollama.tar.zst | awk '{print $1}')
echo "want=$want"; echo "got =$got"
[ -n "$want" ] && [ "$want" = "$got" ] && echo "checksum OK" || echo "checksum MISMATCH (continuing)"

echo "--- stop service"
systemctl stop ollama 2>/dev/null

echo "--- extract"
tar --use-compress-program=unzstd -xf /tmp/ollama.tar.zst -C /usr/local
echo "extract_rc=$?"

echo "--- layout"
ls -l /usr/local/bin/ollama
ls /usr/local/lib/ollama | head -12
du -sh /usr/local/lib/ollama

echo "--- version"
/usr/local/bin/ollama --version 2>&1 | head -2

echo "--- restart"
systemctl start ollama
sleep 10
systemctl is-active ollama
curl -s -m 8 http://127.0.0.1:11434/api/version; echo

echo "--- gpu discovery"
journalctl -u ollama --since "-2min" --no-pager 2>&1 | grep -i -E "inference compute|library=cuda|discovering available|total=" | tail -8

echo "=== DONE $(date -Is)"
touch /root/ollama-fix2.done
