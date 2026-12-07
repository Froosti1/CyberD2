#!/bin/bash
# Shrink the compute buffer so more layers fit in VRAM, then pick the fastest configuration.
set -u
exec >> /root/opt-glm53.log 2>&1
echo "=== OPT $(date -Is)"

BIN=/root/llama-src/build/bin/llama-server
M=/root/models/glm53flash/GLM-5.3-Flash-UD-IQ2_XXS-00001-of-00004.gguf
export LD_LIBRARY_PATH=/root/llama-src/build/bin:${LD_LIBRARY_PATH:-}

try() {  # name ngl ctx batch ubatch threads
  local name=$1 ngl=$2 ctx=$3 b=$4 ub=$5 th=$6
  echo "=== $name : ngl=$ngl ctx=$ctx b=$b ub=$ub t=$th  $(date -Is)"
  pkill -f "llama-server.*glm53" 2>/dev/null; sleep 4
  setsid nohup "$BIN" -m "$M" --host 127.0.0.1 --port 8090 \
    -ngl "$ngl" --tensor-split 1,1,1,1 -fa on \
    -c "$ctx" -b "$b" -ub "$ub" -t "$th" --parallel 1 --jinja --no-webui \
    > "/root/glm53-opt-$name.log" 2>&1 &

  for i in $(seq 1 24); do
    sleep 10
    if curl -s -m 3 http://127.0.0.1:8090/health 2>/dev/null | grep -q '"ok"'; then
      echo "  loaded after $((i*10))s"
      local t0 t1
      t0=$(date +%s%N)
      curl -s -m 300 http://127.0.0.1:8090/v1/chat/completions -H "Content-Type: application/json" \
        -d '{"model":"glm-5.3-flash","messages":[{"role":"user","content":"List ten common HTTP response headers, one per line, no commentary."}],"max_tokens":200,"temperature":0.2}' > /tmp/opt.json
      t1=$(date +%s%N)
      python3 - "$t0" "$t1" "$name" <<'PY'
import json, sys
t0, t1, name = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
try:
    d = json.load(open('/tmp/opt.json'))
    u = d.get('usage') or {}
    ct = u.get('completion_tokens') or 0
    wall = (t1 - t0) / 1e9
    print("  RESULT %s: %d tokens in %.1fs -> %.1f tok/s" % (name, ct, wall, ct / wall if wall else 0))
except Exception as e:
    print("  RESULT %s: bench failed %s" % (name, str(e)[:80]))
PY
      nvidia-smi --query-gpu=index,memory.used --format=csv,noheader | tr '\n' ' '; echo
      echo "$name ngl=$ngl ctx=$ctx" >> /root/glm53-opt-results.txt
      return 0
    fi
    if ! pgrep -f "llama-server.*glm53" >/dev/null; then
      echo "  died: $(grep -i -E 'failed to allocate|out of memory' "/root/glm53-opt-$name.log" | tail -1 | cut -c1-120)"
      return 1
    fi
  done
  return 1
}

# baseline reference
try base38 38 4096 512 512 24 || true
try tighter 39 2048 256 256 24 || true
try max40 40 2048 128 128 24 || true

echo "=== OPT DONE $(date -Is)"
touch /root/opt-glm53.done
