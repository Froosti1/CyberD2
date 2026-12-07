#!/bin/bash
# Serve GLM-4.5-Air Q4_K_M shards with the llama.cpp server bundled in the ollama release.
set -u
exec >> /root/air-serve.log 2>&1
echo "=== SERVE START $(date -Is)"

BIN=/usr/local/lib/ollama/llama-server
DIR=/root/models/glm45air
M="$DIR/GLM-4.5-Air-Q4_K_M-00001-of-00002.gguf"

ls -lh "$DIR"/*.gguf
"$BIN" --version 2>&1 | head -3

echo "--- flags probe"
"$BIN" --help 2>&1 | grep -E "flash-attn|tensor-split|n-gpu-layers|ctx-size|jinja" | head -8

echo "--- launching"
pkill -f "llama-server.*glm45air" 2>/dev/null
sleep 2
setsid nohup "$BIN" \
  -m "$M" \
  --host 127.0.0.1 --port 8080 \
  -ngl 99 --tensor-split 1,1,1,1 \
  -c 32768 -t 16 --parallel 1 \
  --jinja --no-webui \
  > /root/air-server.log 2>&1 &

for i in $(seq 1 40); do
  sleep 10
  if curl -s -m 3 http://127.0.0.1:8080/health 2>/dev/null | grep -q ok; then
    echo "server ready after $((i*10))s"
    break
  fi
done

echo "--- health"
curl -s -m 5 http://127.0.0.1:8080/health; echo
echo "--- gpu"
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
echo "--- log tail"
tail -12 /root/air-server.log

echo "=== SERVE DONE $(date -Is)"
touch /root/air-serve.done
