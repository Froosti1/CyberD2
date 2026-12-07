#!/bin/bash
# ext series with the new dedupe gate: 3 runs, median.
set -u
TAG=glm-4.7-flash-cyber:latest
LOG=/root/ext_series_gate.log
: > "$LOG"

for i in 1 2 3; do
  echo "=== run $i ===" | tee -a "$LOG"
  bash /root/run_one.sh "$TAG" /root/m4_testaspnet.txt ext-gate$i 480 >> "$LOG" 2>&1
  sid=$(awk -F= '/^SID=/{print $2}' "/root/one_ext-gate${i}.log" 2>/dev/null | tail -1)
  echo "sid=$sid" | tee -a "$LOG"
  if [ -n "$sid" ]; then
    python3 /root/mission_score_v3.py "$sid" --expect finding \
      --host testaspnet.vulnweb.com --json "/root/evidence/ext_gate${i}.json" 2>&1 \
      | grep -E 'Выполнено|повтор' | tee -a "$LOG"
  fi
done
echo "GATE_SERIES_DONE" | tee -a "$LOG"
