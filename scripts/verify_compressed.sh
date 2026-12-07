#!/bin/bash
# Step A: verification matrix for the compressed rules.
set -u
MODEL=glm-4.7-flash-cyber:latest
LOG=/tmp/verify_compressed.log
: > "$LOG"

echo "=== A1. XSS mission ===" >> "$LOG"
bash /root/run_one.sh "$MODEL" /root/m1_xss_lab.txt xss-verify 420 >> "$LOG" 2>&1
SID=$(awk -F= '/^SID=/{print $2}' /root/one_xss-verify.log | tail -1)
[ -n "$SID" ] && python3 /root/mission_score_v3.py "$SID" --expect finding \
  --host 127.0.0.1 --json /root/evidence/xss_verify.json >> "$LOG" 2>&1

echo "=== A2. external stand ===" >> "$LOG"
bash /root/run_one.sh "$MODEL" /root/m4_testaspnet.txt ext-verify 480 >> "$LOG" 2>&1
SID=$(awk -F= '/^SID=/{print $2}' /root/one_ext-verify.log | tail -1)
[ -n "$SID" ] && python3 /root/mission_score_v3.py "$SID" --expect finding \
  --host 127.0.0.1 --json /root/evidence/ext_verify.json >> "$LOG" 2>&1

echo "=== A3. probe12 ===" >> "$LOG"
python3 /root/probe12_graded.py "$MODEL" 2>&1 | tail -12 >> "$LOG"

echo "VERIFY_DONE" >> "$LOG"
