#!/bin/bash
# Ночная цепочка: дождаться конца серии 10 миссий, затем двухосевые прогоны
# по всем моделям, затем сводка. Всё пишется в /root/overnight/.
set -u
OUT=/root/overnight
mkdir -p "$OUT"
LOG="$OUT/chain.log"
echo "CHAIN_START $(date -u)" >> "$LOG"

# 1. Ждём завершения серии миссий (до 6 часов).
for i in $(seq 1 360); do
  grep -q "STAGE10_BATCH_DONE" /root/stage10_batch/driver.log 2>/dev/null && break
  sleep 60
done
if grep -q "STAGE10_BATCH_DONE" /root/stage10_batch/driver.log 2>/dev/null; then
  echo "SERIES_DONE $(date -u)" >> "$LOG"
else
  echo "SERIES_TIMEOUT $(date -u)" >> "$LOG"
fi
sleep 30

# 2. Двухосевые прогоны: ollama свободна, миссии больше не идут.
echo "TWO_AXIS_START $(date -u)" >> "$LOG"
for m in glm-4.7-flash-cyber:latest \
         glm-4.7-flash-ft:v43 glm-4.7-flash-ft:v44 glm-4.7-flash-ft:v45 \
         qwen3-30b-a3b-2507:q4km-v3; do
  f=$(echo "$m" | tr ':/' '__')
  echo "RUN $m $(date -u)" >> "$LOG"
  timeout 2400 python3 /root/two_axis_run.py "$m" --runs 1 > "$OUT/2ax_$f.log" 2>&1
  tail -6 "$OUT/2ax_$f.log" >> "$LOG"
  ollama stop "$m" >/dev/null 2>&1
  sleep 8
done
echo "TWO_AXIS_DONE $(date -u)" >> "$LOG"

# 3. Сводка по обоим приборам.
python3 /root/summarize_night.py >> "$LOG" 2>&1
echo "CHAIN_DONE $(date -u)" >> "$LOG"
