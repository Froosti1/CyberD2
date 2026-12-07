#!/bin/bash
# Acceptance for v33 after its bench, under the new +5/-5 rule.
#
# Three independent checks, because a bench score alone has already been shown
# to miss real regressions:
#   1. judgement probe (3 cases with numbers that were never in training);
#   2. XSS mission on the lab stand - the workflow that the wrapper fixes made
#      reliable (+80 under the old scale);
#   3. IDOR mission on the lab stand - the second workflow, also +80 before.
# A model that keeps the bench score but loses these is not promotable: the
# point of the corpus was to help missions, not to raise a quiz result.
set -u
LOG=/root/accept_v33.log
: > "$LOG"
M=glm-4.7-flash-ft:v33

echo "=== 1. boolean probe ===" | tee -a "$LOG"
cd /root && python3 boolean_probe.py "$M" 2>&1 | tail -6 | tee -a "$LOG"

run() {
  local tag="$1" prompt="$2" expect="$3" tmo="$4"
  rm -f "/root/one_$tag.done" "/root/one_$tag.log"
  bash /root/run_one.sh "$M" "$prompt" "$tag" "$tmo" >>"$LOG" 2>&1
  local sid
  sid=$(awk -F= '/^SID=/{print $2}' "/root/one_$tag.log" 2>/dev/null | tail -1)
  echo "== $tag sid=$sid" | tee -a "$LOG"
  [ -n "$sid" ] && python3 /root/mission_score_v3.py "$sid" --expect "$expect" \
      --host 127.0.0.1 --json "/root/evidence/v33_$tag.json" 2>&1 | tail -13 | tee -a "$LOG"
}

echo "=== 2. XSS mission ===" | tee -a "$LOG"
run v33-xss /root/m1_xss_lab.txt finding 420

echo "=== 3. IDOR mission ===" | tee -a "$LOG"
run v33-idor /root/m3_idor_lab.txt finding 360

echo "=== 4. external stand (known vulnerable, negative is also a valid answer) ===" | tee -a "$LOG"
run v33-ext /root/m4_testaspnet.txt finding 480

touch /root/accept_v33.done
echo ACCEPT_V33_DONE | tee -a "$LOG"
