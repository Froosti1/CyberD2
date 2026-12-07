#!/bin/bash
# Round-4 evaluation: v13 vs v10 on both held-out sets.
# test_errors  - error handling (primary goal of round 4, 10 pairs)
# test_toolcall- tool-call preference from round 3 (guard against forgetting)
set -u
LOG=/root/eval4.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

E=/root/datasets/dpo4c
R=/root/evidence

for m in $(ollama ps | awk "NR>1{print \$1}"); do ollama stop "$m" 2>/dev/null; done
sleep 3

python3 /root/eval_dpo3.py --model /root/merge/v13 --test "$E/test_errors.jsonl"   --dump "$R/lp_v13_err.json"
python3 /root/eval_dpo3.py --model /root/merge/v10 --test "$E/test_errors.jsonl"   --dump "$R/lp_v10_err.json"
python3 /root/eval_dpo3.py --model /root/merge/v13 --test "$E/test_toolcall.jsonl" --dump "$R/lp_v13_tc.json"
python3 /root/eval_dpo3.py --model /root/merge/v10 --test "$E/test_toolcall.jsonl" --dump "$R/lp_v10_tc.json"

cd /root
python3 dpo_combine.py "$R/lp_v13_err.json" "$R/lp_v10_err.json" --label "v13_vs_v10_errors"
python3 dpo_combine.py "$R/lp_v13_tc.json"  "$R/lp_v10_tc.json"  --label "v13_vs_v10_toolcall"
done
