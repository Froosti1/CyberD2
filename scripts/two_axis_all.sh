#!/bin/bash
# Двухосевые прогоны строгой рубрики для всех моделей, по одному разу.
# Запускается после серии миссий: ollama выгружает модели между прогонами,
# поэтому миссии не должны идти одновременно.
set -u
OUT=/root/two_axis
mkdir -p "$OUT"
LOG="$OUT/driver.log"
echo "TWO_AXIS_START $(date -u)" >> "$LOG"

for m in glm-4.7-flash-cyber:latest glm-4.7-flash-ft:v43 glm-4.7-flash-ft:v44 \
         glm-4.7-flash-ft:v45 qwen3-30b-a3b-2507:q4km-v3; do
  echo "RUN $m $(date -u)" >> "$LOG"
  timeout 1800 python3 /root/two_axis_run.py "$m" --runs 1 \
      > "$OUT/$(echo "$m" | tr ':/' '__').log" 2>&1
  tail -5 "$OUT/$(echo "$m" | tr ':/' '__').log" >> "$LOG"
  ollama stop "$m" >/dev/null 2>&1
  sleep 5
done

echo "TWO_AXIS_DONE $(date -u)" >> "$LOG"
