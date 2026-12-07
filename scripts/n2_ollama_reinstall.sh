#!/bin/bash
# Replace the source-built ollama (no llama-server runners) with the official release
# that ships lib/ollama/cuda_v12 runners for the RTX 4090s.
set -u
exec >> /root/ollama-reinstall.log 2>&1
echo "=== START $(date -Is)"

URL="https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64.tgz"
echo "--- download $URL"
curl -fL --retry 5 --retry-delay 5 -o /tmp/ollama.tgz "$URL"
echo "download_rc=$?"
ls -lh /tmp/ollama.tgz

echo "--- stop service"
systemctl stop ollama 2>/dev/null

echo "--- backup old binary"
cp -f /usr/local/bin/ollama /root/ollama.old 2>/dev/null || true

echo "--- extract to /usr/local"
tar -xzf /tmp/ollama.tgz -C /usr/local
echo "extract_rc=$?"

echo "--- layout"
ls -l /usr/local/bin/ollama
ls /usr/local/lib/ollama 2>/dev/null | head -10
du -sh /usr/local/lib/ollama 2>/dev/null

echo "--- version"
/usr/local/bin/ollama --version 2>&1 | head -3

echo "--- start service"
systemctl start ollama
sleep 8
systemctl is-active ollama
curl -s -m 8 http://127.0.0.1:11434/api/version; echo

echo "--- gpu discovery"
journalctl -u ollama -n 40 --no-pager 2>&1 | grep -i -E "inference compute|cuda|library=|discovering" | tail -10

echo "=== DONE $(date -Is)"
touch /root/ollama-reinstall.done
