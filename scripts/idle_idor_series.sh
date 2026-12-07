#!/bin/bash
set -u
TAG=glm-4.7-flash-cyber:latest
LOG=/root/idle_idor_series.log
: > "$LOG"

for i in 1 2 3; do
  echo "=== idor run $i ===" | tee -a "$LOG"
  bash /root/run_one.sh "$TAG" /root/m3_idor_lab.txt "idle-idor$i" 360 >> "$LOG" 2>&1
  sid=$(awk -F= '/^SID=/{print $2}' "/root/one_idle-idor${i}.log" 2>/dev/null | tail -1)
  if [ -n "$sid" ]; then
    python3 /root/mission_score_v3.py "$sid" --expect finding --host 127.0.0.1 \
      --json "/root/evidence/idle_idor${i}.json" 2>&1 | grep -E 'Выполнено|повтор' | tee -a "$LOG"
  else
    echo "Выполнено 0 из 8" | tee -a "$LOG"
  fi
done

python3 /usr/local/sbin/harvest_replays_nightly.py >> "$LOG" 2>&1
echo "IDLE_SERIES_DONE" | tee -a "$LOG"
