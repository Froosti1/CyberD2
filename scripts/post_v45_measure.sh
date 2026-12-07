#!/bin/bash
# Ждёт /root/v45.done и последовательно снимает замеры строгим прибором
# и пробой 12. Запускается в фоне, чтобы не держать сессию.
set -u
OUT=/root/post_v45
mkdir -p "$OUT"
LOG="$OUT/driver.log"
echo "WAIT $(date -u)" >> "$LOG"

for i in $(seq 1 600); do
  [ -f /root/v45.done ] && break
  if [ -f /root/v45.fail ]; then echo "V45_FAILED $(date -u)" >> "$LOG"; exit 1; fi
  sleep 60
done
[ -f /root/v45.done ] || { echo "TIMEOUT $(date -u)" >> "$LOG"; exit 1; }
echo "V45_DONE $(date -u) start measurements" >> "$LOG"
cd /root || exit 1

# 1. Строгая рубрика: база, Qwen с исправленным тегом, v45.
for m in glm-4.7-flash-cyber:latest qwen3-30b-a3b-2507:q4km-v3 glm-4.7-flash-ft:v45; do
  f=$(echo "$m" | tr ':/' '__')
  echo "STRICT $m $(date -u)" >> "$LOG"
  timeout 2400 python3 /root/bench_strict.py "$m" --via direct --runs 1 \
      > "$OUT/strict_$f.log" 2>&1
  tail -2 "$OUT/strict_$f.log" >> "$LOG"
  ollama stop "$m" >/dev/null 2>&1
done

# 2. Проба 12: Qwen (прямой маршрут) и v45 (через шим).
echo "PROBE qwen3-30b-a3b-2507:q4km-v3 $(date -u)" >> "$LOG"
timeout 3600 python3 /root/probe12_qwen.py qwen3-30b-a3b-2507:q4km-v3 \
    > "$OUT/probe_qwen_v3.log" 2>&1
ollama stop qwen3-30b-a3b-2507:q4km-v3 >/dev/null 2>&1

echo "PROBE glm-4.7-flash-ft:v45 $(date -u)" >> "$LOG"
timeout 3600 python3 /root/probe12.py glm-4.7-flash-ft:v45 \
    > "$OUT/probe_v45.log" 2>&1
ollama stop glm-4.7-flash-ft:v45 >/dev/null 2>&1

echo "ALL_DONE $(date -u)" >> "$LOG"
