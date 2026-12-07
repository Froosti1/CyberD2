#!/bin/bash
# Post-shim-change verification: XSS x3 + IDOR x3, median; then harvest.
set -u
TAG=glm-4.7-flash-cyber:latest
LOG=/root/verify_post_shim.log
: > "$LOG"

run3() {
  local tag="$1" prompt="$2" host="$3" tmo="$4"
  for i in 1 2 3; do
    echo "=== $tag run $i ===" | tee -a "$LOG"
    bash /root/run_one.sh "$TAG" "$prompt" "${tag}${i}" "$tmo" >> "$LOG" 2>&1
    sid=$(awk -F= '/^SID=/{print $2}' "/root/one_${tag}${i}.log" 2>/dev/null | tail -1)
    if [ -n "$sid" ]; then
      python3 /root/mission_score_v3.py "$sid" --expect finding --host "$host" \
        --json "/root/evidence/postshim_${tag}${i}.json" 2>&1 \
        | grep -E 'Выполнено|повтор' | tee -a "$LOG"
    else
      echo "Выполнено 0 из 8" | tee -a "$LOG"
    fi
  done
}

run3 xss /root/m1_xss_lab.txt 127.0.0.1 420
run3 idor /root/m3_idor_lab.txt 127.0.0.1 360

python3 /usr/local/sbin/harvest_replays_nightly.py >> "$LOG" 2>&1
echo "POSTSHIM_DONE" | tee -a "$LOG"
