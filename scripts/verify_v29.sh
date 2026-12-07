#!/bin/bash
# One shot verification of v29: benchmark on the frozen instrument, then the
# three lab missions with the +10/-15 scorer. Runs fully detached, so a short
# SSH window is enough to start it and a later connection only reads results.
set -u
LOG=/root/verify_v29.log
exec >"$LOG" 2>&1
set -x

MODEL="${1:-glm-4.7-flash-ft:v29}"
cd /root || exit 1
rm -f /root/verify_v29.done /root/verify_v29.fail

# 1. benchmark: same 20 tasks, neutral prompt, 3 runs, 1024 tokens
python3 /root/bench_frozen.py --models "$MODEL" --runs 3 --num-predict 1024 \
  --outdir /root/evidence/frozen1024 || { touch /root/verify_v29.fail; exit 1; }

# 2. lab missions, sequentially, each scored from the database
for pair in "m1_xss_lab.txt:xss" "m2_sqli_lab.txt:sqli" "m3_idor_lab.txt:idor"; do
  FILE="${pair%%:*}"
  NAME="${pair##*:}"
  rm -f "/root/one_v29-$NAME.done" "/root/one_v29-$NAME.log"
  bash /root/run_one.sh "$MODEL" "/root/$FILE" "v29-$NAME" 420
  SID=$(awk -F= '/^SID=/{print $2}' "/root/one_v29-$NAME.log" 2>/dev/null | tail -1)
  if [ -n "$SID" ]; then
    python3 /root/mission_score.py "$SID" --host 127.0.0.1 \
      --json "/root/evidence/score_v29_$NAME.json"
  fi
done

touch /root/verify_v29.done
echo VERIFY_V29_OK
