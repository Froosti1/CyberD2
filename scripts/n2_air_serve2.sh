#!/bin/bash
# Serve GLM-4.5-Air on the 4 GPUs: llama-server needs an explicit CUDA backend path.
set -u
exec >> /root/air-serve2.log 2>&1
echo "=== SERVE2 START $(date -Is)"

BIN=/usr/local/lib/ollama/llama-server
DIR=/root/models/glm45air
M="$DIR/GLM-4.5-Air-Q4_K_M-00001-of-00002.gguf"
CUDA=/usr/local/lib/ollama/cuda_v13

echo "--- stop any previous instance"
pkill -f "llama-server.*glm45air" 2>/dev/null
sleep 3
pgrep -f "llama-server.*glm45air" >/dev/null && { pkill -9 -f "llama-server.*glm45air"; sleep 2; }

echo "--- free VRAM"
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader

echo "--- launch with CUDA backend"
export GGML_BACKEND_PATH="$CUDA"
export LD_LIBRARY_PATH="$CUDA:/usr/local/lib/ollama"

setsid nohup env GGML_BACKEND_PATH="$CUDA" \
  LD_LIBRARY_PATH="$CUDA:/usr/local/lib/ollama" \
  CUDA_VISIBLE_DEVICES=0,1,2,3 \
  "$BIN" -m "$M" \
  --host 127.0.0.1 --port 8080 \
  -ngl 999 --tensor-split 1,1,1,1 \
  -fa on -c 32768 -t 16 --parallel 1 --jinja --no-webui \
  > /root/air-server2.log 2>&1 &

for i in $(seq 1 45); do
  sleep 10
  if curl -s -m 3 http://127.0.0.1:8080/health 2>/dev/null | grep -q ok; then
    echo "ready after $((i*10))s"
    break
  fi
done

echo "--- health"; curl -s -m 5 http://127.0.0.1:8080/health; echo
echo "--- gpu usage"; nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
echo "--- cuda lines"; grep -i -E "cuda|offload|buffer size|no usable" /root/air-server2.log | tail -10

echo "=== SERVE2 DONE $(date -Is)"
touch /root/air-serve2.done
