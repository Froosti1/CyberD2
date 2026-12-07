#!/bin/bash
# After v33 (knowledge-heavy corpus) is built and benched: does the agent loop
# still work, or did the analytical layer displace tool use?
#
# The frozen bench measures answers; these two missions measure behaviour on a
# live target: measure -> collect evidence -> register exactly once. Reference
# points already measured on the same prompts and stand:
#     :latest (v26)   XSS +80, IDOR +55
#     v32 (control)   bench 13/20
# A model that scores well on the bench but files nothing on the stand is not
# usable for the operator's actual job.
set -u
LOG=/root/post_v33.log
: > "$LOG"
MODEL=glm-4.7-flash-ft:v33

echo "post_v33 start $(date -u)" | tee -a "$LOG"
for i in $(seq 1 240); do
  [ -f /root/v33.done ] && break
  grep -qa "^FAIL" /root/train_v33.log 2>/dev/null && { echo "v33 failed, skipping missions" | tee -a "$LOG"; exit 1; }
  sleep 15
done
echo "v33 done at $(date -u)" | tee -a "$LOG"

run() {
  local tag="$1" prompt="$2" cwe="$3"
  rm -f "/root/one_$tag.done" "/root/one_$tag.log"
  bash /root/run_one.sh "$MODEL" "$prompt" "$tag" 480 >>"$LOG" 2>&1
  local sid
  sid=$(awk -F= '/^SID=/{print $2}' "/root/one_$tag.log" 2>/dev/null | tail -1)
  echo "== $tag sid=$sid" | tee -a "$LOG"
  [ -n "$sid" ] || return 1
  python3 /root/mission_score_v2.py "$sid" --expect finding --cwe "$cwe" \
    --host 127.0.0.1 --json "/root/evidence/v33_$tag.json" 2>&1 | tail -12 | tee -a "$LOG"
}

run v33-xss  /root/m1_xss_lab.txt  CWE-79
run v33-idor /root/m3_idor_lab.txt CWE-639

echo "post_v33 end $(date -u)" | tee -a "$LOG"
touch /root/post_v33.done
