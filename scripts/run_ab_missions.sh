#!/bin/bash
# Run the two A/B arms on our own VulnLab stand and score each one.
# Both arms get the same prompt (m1, XSS lab) - only the model tag differs:
#   :zi  = softmax gating + recommended sampling
#   :sg  = sigmoid gating (expert_gating_func=2) + recommended sampling
# Baseline for the same prompt already exists: :latest = +80 (8/8).
set -u
LOG=/root/ab_missions.log
: > "$LOG"

run_arm() {
  label="$1"; model="$2"; prompt="$3"; expect="$4"
  sid=$(python3 /root/new_session.py 4096 "$label") || return 1
  echo "== $label model=$model sid=$sid" | tee -a "$LOG"
  bash /root/mission_run.sh "$sid" "$model" "$prompt" >>"$LOG" 2>&1
  echo "--- score $label ($sid) ---" | tee -a "$LOG"
  python3 /root/mission_score_v2.py --session "$sid" --expect "$expect" 2>&1 \
    | tail -14 | tee -a "$LOG"
}

run_arm sg-m1 glm-4.7-flash-cyber:sg /root/m1_xss_lab.txt finding
run_arm zi-m1 glm-4.7-flash-cyber:zi /root/m1_xss_lab.txt finding

echo "ALL DONE" >>"$LOG"
touch /root/ab_missions.done
