#!/bin/bash
# Sampling experiment: battle model at temp 0.1 vs control 0.25 (already measured).
set -u
TAG=glm-4.7-flash-cyber:t01
LOG=/root/accept_t01.log
WL=/root/.config/cyberstrike/models.whitelist
BAK="$WL.bak-t01"
: > "$LOG"

# 1) build the t01 tag (same weights, temperature 0.1)
ollama show glm-4.7-flash-cyber:latest --modelfile > /tmp/t01.Modelfile
sed -i 's/PARAMETER temperature 0.25/PARAMETER temperature 0.1/' /tmp/t01.Modelfile
ollama create "$TAG" -f /tmp/t01.Modelfile 2>&1 | tail -1 | tee -a "$LOG"
ollama show "$TAG" --modelfile | grep -E 'temperature|top_p' | tee -a "$LOG"

# 2) whitelist the test tag
cp -a "$WL" "$BAK"
grep -q "^$TAG|" "$WL" || echo "$TAG|GLM-4.7-Flash Cyber temp0.1 (тест)|73728|8192" >> "$WL"
python3 /root/sync_models.py --restart >> "$LOG" 2>&1
sleep 8

run3() {
  local tag="$1" prompt="$2" tmo="$3"
  for i in 1 2 3; do
    bash /root/run_one.sh "$TAG" "$prompt" "${tag}${i}" "$tmo" >> "$LOG" 2>&1
    sid=$(awk -F= '/^SID=/{print $2}' "/root/one_${tag}${i}.log" 2>/dev/null | tail -1)
    if [ -n "$sid" ]; then
      python3 /root/mission_score_v3.py "$sid" --expect finding --host 127.0.0.1 \
        --json "/root/evidence/t01_${tag}${i}.json" 2>&1 | grep -oE 'Выполнено [0-9]+ из 8' | head -1 | tee -a "$LOG"
    else
      echo "Выполнено 0 из 8" | tee -a "$LOG"
    fi
  done
}

echo "=== XSS temp0.1 ===" | tee -a "$LOG"
run3 xss /root/m1_xss_lab.txt 420
echo "=== ext temp0.1 ===" | tee -a "$LOG"
run3 ext /root/m4_testaspnet.txt 480

# 3) restore whitelist
cp -a "$BAK" "$WL"
python3 /root/sync_models.py --restart >> "$LOG" 2>&1
echo "T01_DONE" | tee -a "$LOG"
