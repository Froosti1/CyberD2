#!/bin/bash
# IDOR x3 at temp 0.1 (t01 tag) on an idle server, vs control 0.25 (3/8 median).
set -u
TAG=glm-4.7-flash-cyber:t01
LOG=/root/t01_idor_series.log
WL=/root/.config/cyberstrike/models.whitelist
BAK="$WL.bak-t01-idor"
: > "$LOG"

ollama show "$TAG" --modelfile > /dev/null 2>&1 || { echo "t01 tag missing" | tee -a "$LOG"; exit 1; }

cp -a "$WL" "$BAK"
grep -q "^$TAG|" "$WL" || echo "$TAG|GLM temp0.1 test|73728|8192" >> "$WL"
python3 /root/sync_models.py --restart >> "$LOG" 2>&1
sleep 8

for i in 1 2 3; do
  echo "=== t01 idor run $i ===" | tee -a "$LOG"
  bash /root/run_one.sh "$TAG" /root/m3_idor_lab.txt "t01-idor$i" 360 >> "$LOG" 2>&1
  sid=$(awk -F= '/^SID=/{print $2}' "/root/one_t01-idor${i}.log" 2>/dev/null | tail -1)
  if [ -n "$sid" ]; then
    python3 /root/mission_score_v3.py "$sid" --expect finding --host 127.0.0.1 \
      --json "/root/evidence/t01_idor${i}.json" 2>&1 | grep -E 'Выполнено|повтор' | tee -a "$LOG"
  else
    echo "Выполнено 0 из 8" | tee -a "$LOG"
  fi
done

cp -a "$BAK" "$WL"
python3 /root/sync_models.py --restart >> "$LOG" 2>&1
echo "T01_IDOR_DONE" | tee -a "$LOG"
