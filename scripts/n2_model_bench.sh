#!/bin/bash
# Run the same wondertech.ua XSS mission on each local model, one at a time,
# freeing VRAM between runs and recording comparable metrics.
set -u
export HOME=/root
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

LOG=/root/bench-models.log
MET=/root/bench-models.jsonl
BASE=/root/engagements/wondertech.ua/runs
WORK=$BASE/work
CS=/usr/bin/cyberstrike
PROMPT=/root/bench-prompt.txt
ANALYZE=/root/bench_analyze.py
PER_RUN_TIMEOUT=3600

: > "$LOG"
: > "$MET"
mkdir -p "$BASE"

say() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

vram() { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | awk '{s+=$1} END{print s+0}'; }

gpu_split() { nvidia-smi --query-gpu=memory.used --format=csv,noheader | paste -sd' ' -; }

free_gpu() {
  say "stopping backends (current vram=$(vram)MiB)"
  systemctl stop llama-glm53 >/dev/null 2>&1 || true
  for m in $(ollama ps 2>/dev/null | awk 'NR>1{print $1}'); do ollama stop "$m" >/dev/null 2>&1 || true; done
  pkill -f 'llama-server.*gguf' >/dev/null 2>&1 || true
  local v=""
  for i in $(seq 1 40); do
    v=$(vram)
    say "vram=${v}MiB"
    [ "$v" -lt 3000 ] && return 0
    sleep 3
  done
  say "WARN vram still ${v}MiB"
}

warm_ollama() {  # $1 = model name inside ollama
  local m=$1 out
  say "warming $m"
  for i in $(seq 1 30); do
    out=$(curl -s -m 900 http://127.0.0.1:11435/api/generate \
          -d "{\"model\":\"$m\",\"prompt\":\"ok\",\"stream\":false,\"think\":false,\"keep_alive\":\"30m\",\"options\":{\"num_predict\":2}}" 2>/dev/null)
    if echo "$out" | grep -q '"done": *true'; then
      say "warm ok: $(ollama ps | awk 'NR>1{print $1, $3, $4, $5}')"
      say "vram split: $(gpu_split)"
      return 0
    fi
    sleep 5
  done
  say "WARN warm-up failed for $m: $(echo "$out" | head -c 300)"
  return 1
}

warm_llama() {
  say "starting llama-glm53"
  systemctl start --no-block llama-glm53
  local i
  for i in $(seq 1 90); do
    if curl -s -m 5 http://127.0.0.1:8091/health 2>/dev/null | grep -q '"ok"'; then
      say "llama health ok after $((i*10))s; vram split: $(gpu_split)"
      return 0
    fi
    if ! systemctl is-active --quiet llama-glm53; then
      say "ERROR llama-glm53 died: $(systemctl is-active llama-glm53)"
      journalctl -u llama-glm53 --no-pager -n 15 2>/dev/null | tail -15 | tee -a "$LOG"
      return 1
    fi
    sleep 10
  done
  say "WARN llama health timeout; vram=$(vram)MiB"
  return 1
}

run_model() {  # $1 tag  $2 provider/model  $3 backend(ollama|llama)
  local tag=$1 ref=$2 backend=$3
  local dir="$BASE/$tag"
  local jlog="/root/bench-$tag.json"
  rm -rf "$dir"; mkdir -p "$dir"
  rm -rf "$WORK"; mkdir -p "$WORK"

  say "=== RUN $tag ($ref, $backend)"
  free_gpu

  if [ "$backend" = "llama" ]; then
    warm_llama || say "continuing despite llama warm failure"
  else
    warm_ollama "${ref#ollama-local/}" || say "continuing despite ollama warm failure"
  fi

  local t0 t1 wall rc
  t0=$(date +%s)
  timeout "$PER_RUN_TIMEOUT" "$CS" run -m "$ref" --dir "$WORK" --format json \
      --title "bench-$tag" "$(cat "$PROMPT")" > "$jlog" 2>&1
  rc=$?
  t1=$(date +%s)
  wall=$((t1 - t0))

  say "done $tag wall=${wall}s rc=$rc"
  cp -f "$jlog" "$dir/agent.json" 2>/dev/null || true

  python3 "$ANALYZE" "$tag" "$ref" "$wall" "$rc" "$jlog" "$dir" "$WORK" >> "$MET" 2>>"$LOG" || say "analyze failed for $tag"
  tail -1 "$MET" >> "$LOG" 2>/dev/null || true
  rm -rf "$WORK"
}

say "harness start on $(hostname), ctx check: $(systemctl show ollama -p Environment | tr ' ' '\n' | grep OLLAMA_CONTEXT_LENGTH)"
say "preflight wondertech"
curl -s -o /dev/null -m 45 -w 'root http=%{http_code} size=%{size_download}\n' https://wondertech.ua/ 2>&1 | tee -a "$LOG"
curl -s -o /dev/null -m 45 -w 'cables http=%{http_code} size=%{size_download}\n' https://wondertech.ua/cables 2>&1 | tee -a "$LOG"

run_model "glm-4.7-flash" "ollama-local/glm-4.7-flash:latest" ollama
run_model "glm-4.5-air"   "ollama-local/glm-4.5-air:q4km"     ollama
run_model "glm-5.3-flash" "llama-local/glm-5.3-flash"         llama

say "=== SUMMARY"
cat "$MET" | tee -a "$LOG"
say "harness done"
touch /root/bench-models.done
