#!/bin/bash
# Third arm of the experiment: the sigmoid-corrected GGUF on the same workload.
#
# Design (two factors, three tags, same weights):
#   :latest  softmax (no key) + temp 0.25 / rp 1.05 / min_p 0.02
#   :zi      softmax (no key) + temp 0.70 / rp 1.00 / min_p 0.01
#   :sg      sigmoid (key=2)  + temp 0.70 / rp 1.00 / min_p 0.01
# The mission and the rubric are identical, so any difference is attributable
# to those two factors and not to the data.
#
# Waits for the first A/B to finish so only one model occupies the GPUs.
set -u
LOG=/root/eval_sg.log
exec >"$LOG" 2>&1
set -x

cd /root || exit 1
rm -f /root/eval_sg.done /root/eval_sg.fail

# --- wait for the first experiment, bounded
for i in $(seq 1 120); do
  [ -f /root/ab_sampling.done ] && break
  sleep 30
done
echo "ab_sampling done marker: $(ls /root/ab_sampling.done 2>/dev/null || echo НЕТ)"
date -u

run() {
  local model="$1" tag="$2" prompt="$3" tmo="${4:-420}"
  rm -f "/root/one_$tag.done" "/root/one_$tag.log"
  bash /root/run_one.sh "$model" "$prompt" "$tag" "$tmo"
  local sid
  sid=$(awk -F= '/^SID=/{print $2}' "/root/one_$tag.log" 2>/dev/null | tail -1)
  echo "== $tag model=$model sid=$sid"
  if [ -n "$sid" ]; then
    python3 /root/mission_score_v2.py "$sid" --host 127.0.0.1 \
      --host testaspnet.vulnweb.com --json "/root/evidence/sg_$tag.json"
  fi
}

# same two missions as the first experiment
run glm-4.7-flash-cyber:sg "sg-ext" /root/m4_testaspnet.txt 420
run glm-4.7-flash-cyber:sg "sg-idor" /root/m3_idor_lab.txt 360

# and the frozen instrument, which is the sensitive measure of quality/looping
python3 /root/bench_frozen.py --models glm-4.7-flash-cyber:sg --runs 3 \
  --num-predict 1024 --outdir /root/evidence/frozen1024

touch /root/eval_sg.done
echo EVAL_SG_OK
