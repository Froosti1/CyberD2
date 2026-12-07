#!/usr/bin/env python3
"""Patch accept_model.sh: each mission runs 3x, verdict = median score.

Single-run mission scores are measured high-variance (IDOR 3/8..8/8 on the same
config), so acceptance decisions must use the median of 3 runs.
"""
import re
import sys
from pathlib import Path

path = Path("/root/accept_model.sh")
src = path.read_text(encoding="utf-8")

helper = r'''
run3() {
  local tag="$1" prompt="$2" expect="$3" tmo="$4"
  local scores=() outs=() i sid
  for i in 1 2 3; do
    rm -f "/root/one_${tag}${i}.done" "/root/one_${tag}${i}.log"
    bash /root/run_one.sh "$M" "$prompt" "${tag}${i}" "$tmo" >>"$LOG" 2>&1
    sid=$(awk -F= '/^SID=/{print $2}' "/root/one_${tag}${i}.log" 2>/dev/null | tail -1)
    echo "== ${tag}${i} sid=$sid" | tee -a "$LOG"
    local out
    if [ -n "$sid" ]; then
      out=$(python3 /root/mission_score_v3.py "$sid" --expect "$expect" \
          --host 127.0.0.1 --json "/root/evidence/${L}_${tag}${i}.json" 2>&1 \
          | grep -oE 'Выполнено [0-9]+ из 8' | head -1)
      python3 /root/mission_score_v3.py "$sid" --expect "$expect" \
          --host 127.0.0.1 --json "/root/evidence/${L}_${tag}${i}.json" 2>&1 \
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
'''

# replace the three mission invocations
old = (
    'echo "=== 2. XSS mission ===" | tee -a "$LOG"\n'
    'run "${L}-xss" /root/m1_xss_lab.txt finding 420\n\n'
    'echo "=== 3. IDOR mission ===" | tee -a "$LOG"\n'
    'run "${L}-idor" /root/m3_idor_lab.txt finding 360\n\n'
    'echo "=== 4. external stand ===" | tee -a "$LOG"\n'
    'run "${L}-ext" /root/m4_testaspnet.txt finding 480\n'
)
new = (
    'echo "=== 2. XSS mission (3 прогона, медиана) ===" | tee -a "$LOG"\n'
    'run3 "${L}-xss" /root/m1_xss_lab.txt finding 420\n\n'
    'echo "=== 3. IDOR mission (3 прогона, медиана) ===" | tee -a "$LOG"\n'
    'run3 "${L}-idor" /root/m3_idor_lab.txt finding 360\n\n'
    'echo "=== 4. external stand (3 прогона, медиана) ===" | tee -a "$LOG"\n'
    'run3 "${L}-ext" /root/m4_testaspnet.txt finding 480\n'
)

assert old in src, "mission block not found"
src = src.replace(old, new, 1)
# insert run3 helper right after the run() function definition
anchor = "echo \"=== 2. XSS mission"
assert anchor in src
src = src.replace(anchor, helper + anchor, 1)

path.with_suffix(".bak-20261128-multi").write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(src, encoding="utf-8")
print("patched: 3 runs per mission, median verdict")
