#!/bin/bash
# Re-run GLM-5.3 only, with 80k context and 8k output budget.
set -u
export HOME=/root
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

LOG=/root/final-bench.log
MET=/root/final-bench.jsonl
BASE=/root/engagements/wondertech.ua/runs
WORK="$BASE/work"
PROMPT=/root/bench-prompt.txt

say() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }
vram() { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | awk '{s+=$1} END {print s+0}'; }

tag=final-53b
ref=llama-local/glm-5.3-flash
dir="$BASE/$tag"
jlog="/root/final-$tag.json"
rm -rf "$dir" "$WORK"; mkdir -p "$dir" "$WORK"

say "=== RUN $tag ($ref, llama, 80k ctx)"
pkill -f 'llama-server.*gguf' >/dev/null 2>&1 || true
for i in $(seq 1 40); do [ "$(vram)" -lt 3000 ] && break; sleep 3; done
systemctl start --no-block llama-glm53
for i in $(seq 1 90); do
  if curl -s -m 5 http://127.0.0.1:8091/health 2>/dev/null | grep -q '"ok"'; then
    say "llama health ok after $((i*10))s; vram split: $(nvidia-smi --query-gpu=memory.used --format=csv,noheader | paste -sd' ' -)"
    break
  fi
  systemctl is-active --quiet llama-glm53 || { say "ERROR llama died"; exit 1; }
  sleep 10
done

t0=$(date +%s)
timeout 2400 /usr/bin/cyberstrike run -m "$ref" --dir "$WORK" --format json \
    --title "bench-$tag" "$(cat "$PROMPT")" > "$jlog" 2>&1
rc=$?
t1=$(date +%s); wall=$((t1 - t0))
say "done $tag wall=${wall}s rc=$rc"
cp -f "$jlog" "$dir/agent.json" 2>/dev/null || true
python3 /root/bench_analyze.py "$tag" "$ref" "$wall" "$rc" "$jlog" "$dir" "$WORK" >> "$MET" 2>>"$LOG" || say "analyze failed"
tail -1 "$MET" >> "$LOG"
rm -rf "$WORK"
touch /root/bench-53b.done
