#!/bin/bash
# Serve GLM-5.3-Flash (IQ2_XXS) on 4x RTX 4090 with llama.cpp master (GLM5_NEXT support).
set -u
exec >> /root/serve-glm53.log 2>&1
echo "=== SERVE START $(date -Is)"

BIN=/root/llama-src/build/bin/llama-server
D=/root/models/glm53flash
M="$D/GLM-5.3-Flash-UD-IQ2_XXS-00001-of-00004.gguf"
CTX="${CTX:-8192}"

echo "--- free VRAM"
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader

echo "--- stop old instances"
pkill -f "llama-server.*glm53" 2>/dev/null
pkill -f "llama-server.*glm45air" 2>/dev/null
sleep 3

echo "--- launch (ctx=$CTX)"
export LD_LIBRARY_PATH=/root/llama-src/build/bin:${LD_LIBRARY_PATH:-}

setsid nohup "$BIN" \
  -m "$M" \
  --host 127.0.0.1 --port 8090 \
  -ngl 999 --tensor-split 1,1,1,1 \
  -fa on -c "$CTX" -t 16 --parallel 1 \
  --jinja --no-webui \
  --n-cpu-moe 0 \
  > /root/glm53-server.log 2>&1 &

echo "--- waiting for load"
for i in $(seq 1 90); do
  sleep 10
  if curl -s -m 3 http://127.0.0.1:8090/health 2>/dev/null | grep -q '"ok"'; then
    echo "ready after $((i*10))s"
    break
  fi
  if ! pgrep -f "llama-server.*glm53" >/dev/null; then
    echo "PROCESS DIED after $((i*10))s"
    break
  fi
done

echo "--- health"; curl -s -m 8 http://127.0.0.1:8090/health; echo
echo "--- vram after load"; nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
echo "--- log: offload summary"; grep -i -E "offloaded|buffer size|KV self|model size|n_ctx|error|failed" /root/glm53-server.log | tail -14

echo "=== SERVE DONE $(date -Is)"
touch /root/serve-glm53.done
