#!/bin/bash
# Definitive pass: same mission, same 95-tool surface, same 73k context for all three models.
set -u
export HOME=/root
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

LOG=/root/final-bench.log
MET=/root/final-bench.jsonl
BASE=/root/engagements/wondertech.ua/runs
WORK="$BASE/work"
PROMPT=/root/bench-prompt.txt

: > "$LOG"
: > "$MET"

say() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

vram() { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | awk '{s+=$1} END {print s+0}'; }

warm_ollama() {
  local model="$1" i
  for i in $(seq 1 60); do
    if curl -fsS --max-time 20 "http://127.0.0.1:11435/api/ps" >/dev/null 2>&1; then break; fi
    sleep 2
  done
  local resp
  resp=$(curl -sS --max-time 300 -X POST http://127.0.0.1:11435/api/generate \
    -H 'Content-Type: application/json' \
    -d "{\"model\":\"$model\",\"prompt\":\"ok\",\"stream\":false,\"options\":{\"num_predict\":1}}")
  echo "$resp" | grep -q '"done": *true' || { echo "WARM FAIL: $resp" >&2; return 1; }
  return 0
}

preflight() {
  local code size
  size=$(curl -s -o /dev/null -w '%{size_download}' -m 30 'https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D=11/2012' || true)
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 30 'https://wondertech.ua/' || true)
  echo "preflight root=$code cables_canary=$size"
}

run_one() {
  local tag="$1" ref="$2" backend="$3" timeout_s="$4"
  local dir="$BASE/$tag"
  local jlog="/root/final-$tag.json"
  rm -rf "$dir"; mkdir -p "$dir"
  rm -rf "$WORK"; mkdir -p "$WORK"

  say "=== RUN $tag ($ref, $backend)"
  # free VRAM
  systemctl stop llama-glm53 >/dev/null 2>&1 || true
  for m in $(ollama ps 2>/dev/null | awk 'NR>1{print $1}'); do ollama stop "$m" >/dev/null 2>&1 || true; done
  pkill -f 'llama-server.*gguf' >/dev/null 2>&1 || true
  local i
  for i in $(seq 1 40); do [ "$(vram)" -lt 3000 ] && break; sleep 3; done
  say "vram before load: $(vram) MiB"

  if [ "$backend" = "llama" ]; then
    systemctl start --no-block llama-glm53
    for i in $(seq 1 90); do
      if curl -s -m 5 http://127.0.0.1:8091/health 2>/dev/null | grep -q '"ok"'; then
        say "llama health ok after $((i*10))s; vram split: $(nvidia-smi --query-gpu=memory.used --format=csv,noheader | paste -sd' ' -)"
        break
      fi
      if ! systemctl is-active --quiet llama-glm53; then
        say "ERROR llama-glm53 died"; journalctl -u llama-glm53 --no-pager -n 10 | tail -10 | tee -a "$LOG"; return 1
      fi
      sleep 10
    done
  else
    say "warming $ref"
    if ! warm_ollama "${ref#ollama-local/}"; then say "WARM FAILED for $tag"; return 1; fi
    say "vram split: $(nvidia-smi --query-gpu=memory.used --format=csv,noheader | paste -sd' ' -)"
  fi

  local t0 t1 wall rc
  t0=$(date +%s)
  timeout "$timeout_s" /usr/bin/cyberstrike run -m "$ref" --dir "$WORK" --format json \
      --title "bench-$tag" "$(cat "$PROMPT")" > "$jlog" 2>&1
  rc=$?
  t1=$(date +%s); wall=$((t1 - t0))
  say "done $tag wall=${wall}s rc=$rc"
  cp -f "$jlog" "$dir/agent.json" 2>/dev/null || true
  python3 /root/bench_analyze.py "$tag" "$ref" "$wall" "$rc" "$jlog" "$dir" "$WORK" >> "$MET" 2>>"$LOG" || say "analyze failed"
  tail -1 "$MET" >> "$LOG"
  rm -rf "$WORK"
}

say "final bench start"
say "$(preflight)"

run_one final-flash "ollama-local/glm-4.7-flash:latest"      ollama 1800
run_one final-air   "ollama-local/glm-4.5-air:q4km-73k"      ollama 2700
run_one final-53    "llama-local/glm-5.3-flash"              llama  2400

say "=== FINAL SUMMARY"
cat "$MET" | tee -a "$LOG"
say "final bench done"
touch /root/final-bench.done
