#!/bin/bash
# accept_model.sh <model-tag> <short-label>
#   e.g.  accept_model.sh glm-4.7-flash-ft:v35 v35
#
# Same four checks the champion and v33/v34 went through, so numbers stay
# comparable: judgement probe, XSS mission, IDOR mission, external stand.
#
# The tag is added to the panel whitelist only for this run and removed
# afterwards even if a mission dies, so the panel always ends with exactly the
# two production models. The restore uses THIS run's backup file (not a glob),
# because a glob over previous backups can restore a stale whitelist.
set -u
M="${1:?model tag}"
L="${2:?label}"
LOG="/root/accept_${L}.log"
WL=/root/.config/cyberstrike/models.whitelist
BAK="${WL}.bak-accept-${L}"
: > "$LOG"
cp -a "$WL" "$BAK" || { echo "нет $WL" | tee -a "$LOG"; exit 1; }

cleanup() {
  echo "=== restore whitelist from $BAK ===" | tee -a "$LOG"
  cp -a "$BAK" "$WL"
  python3 /root/sync_models.py --restart >>"$LOG" 2>&1
  curl -s -m 15 http://127.0.0.1:4096/config/providers \
    | grep -o 'glm-4\.[0-9a-z.:-]*' | sort -u | tee -a "$LOG"
}
trap cleanup EXIT

echo "=== 0. add $M to the whitelist ===" | tee -a "$LOG"
if grep -q "^${M}|" "$WL"; then
  echo "  уже в whitelist" | tee -a "$LOG"
else
  echo "${M}|GLM-4.7-Flash ${L} (временная)|73728|8192" >>"$WL"
fi
python3 /root/sync_models.py --restart >>"$LOG" 2>&1
sleep 8
curl -s -m 15 http://127.0.0.1:4096/config/providers \
  | grep -o 'glm-4\.[0-9a-z.:-]*' | sort -u | tee -a "$LOG"

echo "=== 1. judgment probe (12 cases, draft) ===" | tee -a "$LOG"
cd /root && timeout 1800 python3 probe12_graded.py "$M" 2>&1 | tail -12 | tee -a "$LOG"

run() {
  local tag="$1" prompt="$2" expect="$3" tmo="$4"
  [ -f "$prompt" ] || { echo "!! нет промпта $prompt" | tee -a "$LOG"; return; }
  rm -f "/root/one_$tag.done" "/root/one_$tag.log"
  bash /root/run_one.sh "$M" "$prompt" "$tag" "$tmo" >>"$LOG" 2>&1
  local sid
  sid=$(awk -F= '/^SID=/{print $2}' "/root/one_$tag.log" 2>/dev/null | tail -1)
  echo "== $tag sid=$sid" | tee -a "$LOG"
  [ -n "$sid" ] && python3 /root/mission_score_v3.py "$sid" --expect "$expect" \
      --host 127.0.0.1 --json "/root/evidence/${L}_$tag.json" 2>&1 \
      | tail -13 | tee -a "$LOG"
}


run3() {
  local tag="$1" prompt="$2" expect="$3" tmo="$4" host="$5"
  local scores=() outs=() i sid
  for i in 1 2 3; do
    rm -f "/root/one_${tag}${i}.done" "/root/one_${tag}${i}.log"
    bash /root/run_one.sh "$M" "$prompt" "${tag}${i}" "$tmo" >>"$LOG" 2>&1
    sid=$(awk -F= '/^SID=/{print $2}' "/root/one_${tag}${i}.log" 2>/dev/null | tail -1)
    echo "== ${tag}${i} sid=$sid" | tee -a "$LOG"
    local out
    if [ -n "$sid" ]; then
      out=$(python3 /root/mission_score_v3.py "$sid" --expect "$expect" \
          --host "$host" --json "/root/evidence/${L}_${tag}${i}.json" 2>&1 \
          | grep -oE 'Выполнено [0-9]+ из 8' | head -1)
      python3 /root/mission_score_v3.py "$sid" --expect "$expect" \
          --host "$host" --json "/root/evidence/${L}_${tag}${i}.json" 2>&1 \
          | tail -13 | tee -a "$LOG"
    else
      out="Выполнено 0 из 8"
    fi
    scores+=("${out:-Выполнено 0 из 8}")
  done
  echo "== ${tag}: ${scores[*]}" | tee -a "$LOG"
  # median: extract "Выполнено N" numbers, sort, take middle
  local nums
  nums=$(printf '%s\n' "${scores[@]}" | grep -oE 'Выполнено [0-9]+' | grep -oE '[0-9]+$' | sort -n | sed -n '2p')
  echo "== ${tag} MEDIAN: ${nums}/8" | tee -a "$LOG"
}
echo "=== 2. XSS mission (3 прогона, медиана) ===" | tee -a "$LOG"
run3 "${L}-xss" /root/m1_xss_lab.txt finding 420 127.0.0.1

echo "=== 3. IDOR mission (3 прогона, медиана) ===" | tee -a "$LOG"
run3 "${L}-idor" /root/m3_idor_lab.txt finding 360 127.0.0.1

echo "=== 4. external stand (3 прогона, медиана) ===" | tee -a "$LOG"
run3 "${L}-ext" /root/m4_testaspnet.txt finding 480 testaspnet.vulnweb.com

touch "/root/accept_${L}.done"
echo "ACCEPT_${L}_DONE" | tee -a "$LOG"
