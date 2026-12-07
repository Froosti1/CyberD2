#!/bin/bash
# Acceptance for v34 under the +5/-5 rule.
#
# Same three checks the champion and v33 went through, so the numbers are
# comparable: judgement probe, XSS mission, IDOR mission, external stand.
# The tag is added to the whitelist only for the run and removed afterwards,
# even if a mission fails - the panel must end with exactly two models.
set -u
LOG=/root/accept_v34.log
: > "$LOG"
M=glm-4.7-flash-ft:v34
WL=/root/.config/cyberstrike/models.whitelist
cp -a "$WL" "$WL.bak-accept-v34-$(date -u +%H%M%S)"

cleanup() {
  echo "=== restore whitelist ===" | tee -a "$LOG"
  grep -v "glm-4.7-flash-ft:v34|" "$WL.bak-accept-v34-"* > "$WL.tmp" 2>/dev/null \
    && mv "$WL.tmp" "$WL"
  python3 /root/sync_models.py --restart >>"$LOG" 2>&1
  curl -s -m 15 http://127.0.0.1:4096/config/providers \
    | grep -o 'glm-4\.[0-9a-z.:-]*' | sort -u | tee -a "$LOG"
}
trap cleanup EXIT

echo "=== 0. add $M to the whitelist ===" | tee -a "$LOG"
grep -q "glm-4.7-flash-ft:v34|" "$WL" || \
  echo 'glm-4.7-flash-ft:v34|GLM-4.7-Flash r20 (временная)|73728|8192' >> "$WL"
python3 /root/sync_models.py --restart >>"$LOG" 2>&1
sleep 6
curl -s -m 15 http://127.0.0.1:4096/config/providers \
  | grep -o 'glm-4\.[0-9a-z.:-]*' | sort -u | tee -a "$LOG"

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
      --host 127.0.0.1 --json "/root/evidence/v34_$tag.json" 2>&1 | tail -13 | tee -a "$LOG"
}

echo "=== 2. XSS mission ===" | tee -a "$LOG"
run v34-xss /root/m1_xss_lab.txt finding 420

echo "=== 3. IDOR mission ===" | tee -a "$LOG"
run v34-idor /root/m3_idor_lab.txt finding 360

echo "=== 4. external stand ===" | tee -a "$LOG"
run v34-ext /root/m4_testaspnet.txt finding 480

touch /root/accept_v34.done
echo ACCEPT_V34_DONE | tee -a "$LOG"
