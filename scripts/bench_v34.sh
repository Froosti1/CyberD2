#!/bin/bash
# Wait for the round-20 tag, then measure it against the champion on the frozen
# clean bench (the only instrument that is not contaminated), and run the
# boolean-SQLi probe on the same weights.
set -u
rm -f /root/bench_v34.done
for _ in $(seq 1 160); do
  [ -f /root/v34.done ] && break
  [ -f /root/v34.fail ] && { echo "TRAIN FAILED" > /root/bench_v34.log; exit 1; }
  sleep 30
done
[ -f /root/v34.done ] || exit 1
cd /root || exit 1
{
  echo "=== bench_clean: v34 vs champion ==="
  python3 /root/bench_clean.py --models glm-4.7-flash-ft:v34 \
    glm-4.7-flash-cyber:latest --runs 2 --num-predict 512 \
    --outdir /root/evidence/clean_v34
  echo
  echo "=== boolean probe: v34 ==="
  python3 /root/boolean_probe.py glm-4.7-flash-ft:v34
} > /root/bench_v34.log 2>&1
echo DONE > /root/bench_v34.done
