#!/bin/bash
# Fit GLM-5.3-Flash by keeping the last layers on CPU (-ngl), which does change the CUDA buffers.
set -u
exec >> /root/serve-glm53c.log 2>&1
echo "=== NGL SERVE $(date -Is)"

BIN=/root/llama-src/build/bin/llama-server
D=/root/models/glm53flash
M="$D/GLM-5.3-Flash-UD-IQ2_XXS-00001-of-00004.gguf"
export LD_LIBRARY_PATH=/root/llama-src/build/bin:${LD_LIBRARY_PATH:-}

pkill -f "llama-server.*glm53" 2>/dev/null
sleep 4

for NGL in 41 38 35 32; do
  echo "=== trying -ngl $NGL  $(date -Is)"
  pkill -f "llama-server.*glm53" 2>/dev/null
  sleep 4

  setsid nohup "$BIN" \
    -m "$M" --host 127.0.0.1 --port 8090 \
    -ngl "$NGL" --tensor-split 1,1,1,1 \
    -fa on -c 8192 -t 20 --parallel 1 \
    --jinja --no-webui \
    > "/root/glm53-ngl-$NGL.log" 2>&1 &

  ok=0
  for i in $(seq 1 21); do
    sleep 10
    if curl -s -m 3 http://127.0.0.1:8090/health 2>/dev/null | grep -q '"ok"'; then
      ok=1; echo "LOADED with ngl=$NGL after $((i*10))s"; break
    fi
    if ! pgrep -f "llama-server.*glm53" >/dev/null; then
      echo "died at ngl=$NGL"
      grep -i -E "allocating .* MiB|failed to allocate" "/root/glm53-ngl-$NGL.log" | tail -2 | cut -c1-150
      break
    fi
  done

  if [ "$ok" = "1" ]; then
    echo "--- vram"; nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
    echo "--- offload summary"; grep -i -E "offloaded|buffer size" "/root/glm53-ngl-$NGL.log" | tail -8
    echo "$NGL" > /root/glm53-ngl-selected.txt
    break
  fi
done

echo "=== NGL DONE $(date -Is)"
touch /root/serve-glm53c.done
