#!/bin/bash
# Try increasing --n-cpu-moe values until GLM-5.3-Flash fits and answers.
set -u
exec >> /root/serve-glm53b.log 2>&1
echo "=== ADAPTIVE SERVE $(date -Is)"

BIN=/root/llama-src/build/bin/llama-server
D=/root/models/glm53flash
M="$D/GLM-5.3-Flash-UD-IQ2_XXS-00001-of-00004.gguf"
export LD_LIBRARY_PATH=/root/llama-src/build/bin:${LD_LIBRARY_PATH:-}

for N in 4 8 12 16; do
  echo "=== trying --n-cpu-moe $N  $(date -Is)"
  pkill -f "llama-server.*glm53" 2>/dev/null
  sleep 4

  setsid nohup "$BIN" \
    -m "$M" --host 127.0.0.1 --port 8090 \
    -ngl 999 --tensor-split 1,1,1,1 \
    -fa on -c 8192 -t 16 --parallel 1 \
    --jinja --no-webui \
    --n-cpu-moe "$N" \
    > "/root/glm53-server-$N.log" 2>&1 &

  ok=0
  for i in $(seq 1 18); do
    sleep 10
    if curl -s -m 3 http://127.0.0.1:8090/health 2>/dev/null | grep -q '"ok"'; then
      ok=1; echo "LOADED with ncmoe=$N after $((i*10))s"; break
    fi
    if ! pgrep -f "llama-server.*glm53" >/dev/null; then
      echo "died at ncmoe=$N"; tail -3 "/root/glm53-server-$N.log" | cut -c1-160
      break
    fi
  done

  if [ "$ok" = "1" ]; then
    echo "--- vram"; nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
    echo "--- offload"; grep -i -E "offloaded|buffer size" "/root/glm53-server-$N.log" | tail -8
    echo "SELECTED_NCMOE=$N" > /root/glm53-selected.txt
    break
  fi
done

echo "=== ADAPTIVE DONE $(date -Is)"
touch /root/serve-glm53b.done
