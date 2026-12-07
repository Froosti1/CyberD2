#!/bin/bash
# Extra pass: re-run one model with the hardened prompt (v2) for a fair comparison.
set -u
export HOME=/root
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

LOG=/root/bench-models.log
MET=/root/bench-models.jsonl
BASE=/root/engagements/wondertech.ua/runs
WORK=$BASE/work
CS=/usr/bin/cyberstrike

say() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

vram() { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | awk '{s+=$1} END{print s+0}'; }

tag=glm-4.7-flash-v2
ref=ollama-local/glm-4.7-flash:latest
dir="$BASE/$tag"
jlog="/root/bench-$tag.json"

rm -rf "$dir" "$WORK"; mkdir -p "$dir" "$WORK"
say "=== EXTRA RUN $tag (prompt v2)"

systemctl stop llama-glm53 >/dev/null 2>&1 || true
for m in $(ollama ps 2>/dev/null | awk 'NR>1{print $1}'); do ollama stop "$m" >/dev/null 2>&1 || true; done
for i in $(seq 1 20); do [ "$(vram)" -lt 3000 ] && break; sleep 3; done

curl -s -m 600 http://127.0.0.1:11435/api/generate \
  -d '{"model":"glm-4.7-flash:latest","prompt":"ok","stream":false,"think":false,"keep_alive":"20m","options":{"num_predict":2}}' >/dev/null 2>&1
say "warm done: $(ollama ps | awk 'NR>1{print $1, $3, $4, $5}')"

t0=$(date +%s)
timeout 1800 "$CS" run -m "$ref" --dir "$WORK" --format json --title "bench-$tag" "$(cat /root/bench-prompt.txt)" > "$jlog" 2>&1
rc=$?
t1=$(date +%s)
wall=$((t1 - t0))
say "done $tag wall=${wall}s rc=$rc"

cp -f "$jlog" "$BASE/glm-4.7-flash/agent-v2.json" 2>/dev/null || true
python3 /root/bench_analyze.py "$tag" "$ref" "$wall" "$rc" "$jlog" "$dir" "$WORK" >> "$MET" 2>>"$LOG" || say "analyze failed"
tail -1 "$MET" >> "$LOG"
rm -rf "$WORK"
touch /root/bench-extra.done
