#!/bin/bash
# Round 19 chain, unattended:
#   0. one more attempt to close the testaspnet finding on the champion,
#      now that the shim hoists policy hints into the leading system block
#      and the mission prompt targets the real vulnerable endpoint;
#   1. v32 = control: trained on sft20 (replay + real trajectories + rules),
#      answers "does more real-trajectory data alone help?";
#   2. v33 = knowledge: trained on sft19 (sft20 + filtered external corpus),
#      answers "does the knowledge layer help or hurt the agent loop?".
# Both from v26 with the champion's placement and sampling, so each bench line
# is a clean A/B against :latest = 16/20.
set -u
LOG=/root/chain19.log
: > "$LOG"
echo "chain19 start $(date -u)" | tee -a "$LOG"

if [ ! -f /root/one_ta6.done ]; then
  echo "--- ta6: close the external finding ---" | tee -a "$LOG"
  rm -f /root/one_ta6.done /root/one_ta6.log
  bash /root/run_one.sh glm-4.7-flash-cyber:latest /root/m4_testaspnet.txt ta6 480 >>"$LOG" 2>&1
  sid=$(awk -F= '/^SID=/{print $2}' /root/one_ta6.log 2>/dev/null | tail -1)
  echo "ta6 sid=$sid" | tee -a "$LOG"
  if [ -n "$sid" ]; then
    python3 /root/mission_score_v2.py "$sid" --cwe CWE-89 \
      --host testaspnet.vulnweb.com --json /root/evidence/ta6.json >>"$LOG" 2>&1
    tail -12 "$LOG" | grep -aE "Выполнено|Итог" | tee -a "$LOG"
  fi
fi

echo "--- v32: control corpus sft20 ---" | tee -a "$LOG"
[ -f /root/v32.done ] || bash /root/train_round.sh sft20 v32 glm-4.7-flash-ft:v32 >>"$LOG" 2>&1

echo "--- v33: knowledge corpus sft19 ---" | tee -a "$LOG"
[ -f /root/v33.done ] || bash /root/train_round.sh sft19 v33 glm-4.7-flash-ft:v33 >>"$LOG" 2>&1

echo "chain19 end $(date -u)" | tee -a "$LOG"
