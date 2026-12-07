#!/bin/bash
# Re-measure the non-knowledge categories on instrument v1.1, because the v1.0
# rubric punished wording instead of meaning (see report 12.9). K is not
# re-run: its rubric did not change after the clean_k run.
set -u
LOG=/root/bench_v11.log
: >"$LOG"
cd /root || exit 1
python3 /root/bench_clean.py \
  --models glm-4.7-flash:latest \
           glm-4.7-flash-cyber:latest \
           glm-4.7-flash-ft:v32 \
           glm-4.7-flash-ft:v33 \
  --cats H S T R P --runs 2 --num-predict 512 \
  --outdir /root/evidence/clean2 >>"$LOG" 2>&1
python3 /root/merge_bench.py >>"$LOG" 2>&1
touch /root/bench_v11.done
