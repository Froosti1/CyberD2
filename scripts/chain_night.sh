#!/bin/bash
# Unattended night chain:
#   1. wait for the running sigmoid evaluation to finish (it owns the GPU),
#   2. run the third 2x2 cell (:zi on the external mission),
#   3. train round 18 with LoRA on the routed experts, merge, quantize, tag, bench.
set -u
LOG=/root/chain_night.log
: > "$LOG"

echo "chain start $(date -u)" | tee -a "$LOG"
for i in $(seq 1 270); do
  pgrep -f 'bash /root/eval_sg[.]sh' >/dev/null || break
  sleep 20
done
echo "eval_sg finished or timeout at $(date -u)" | tee -a "$LOG"

if [ ! -f /root/zi_ext.done ]; then
  echo "--- zi-ext run ---" | tee -a "$LOG"
  bash /root/run_zi_ext.sh >>"$LOG" 2>&1
fi

echo "--- round 18 ---" | tee -a "$LOG"
bash /root/run_v6.sh >>"$LOG" 2>&1
echo "chain end $(date -u)" | tee -a "$LOG"
