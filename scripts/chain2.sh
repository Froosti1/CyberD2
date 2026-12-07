#!/bin/bash
# After the frozen bench of :sg finishes: run the :zi cell, then round 18 training.
set -u
LOG=/root/chain2.log
: > "$LOG"
echo "chain2 start $(date -u)" | tee -a "$LOG"
for i in $(seq 1 120); do
  pgrep -f 'bench_frozen[.]py' >/dev/null || break
  sleep 20
done
echo "bench finished or timeout $(date -u)" | tee -a "$LOG"

if [ ! -f /root/zi_ext.done ]; then
  bash /root/run_zi_ext.sh >>"$LOG" 2>&1
fi

bash /root/run_v6.sh >>"$LOG" 2>&1
echo "chain2 end $(date -u)" | tee -a "$LOG"
