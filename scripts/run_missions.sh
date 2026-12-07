#!/bin/bash
# Run several lab missions one after another for one model.
# Usage: run_missions.sh <model> <tag-prefix> [timeout-per-mission]
set -u
MODEL="${1:?model}"
TAG="${2:?tag}"
TMO="${3:-420}"

for pair in "m1_xss_lab.txt:xss" "m2_sqli_lab.txt:sqli" "m3_idor_lab.txt:idor"; do
  FILE="${pair%%:*}"
  NAME="${pair##*:}"
  rm -f "/root/one_${TAG}-${NAME}.done" "/root/one_${TAG}-${NAME}.log"
  echo "=== $MODEL -> $NAME $(date -u +%H:%M:%S)"
  bash /root/run_one.sh "$MODEL" "/root/$FILE" "${TAG}-${NAME}" "$TMO"
done
echo "ALL MISSIONS DONE $(date -u +%H:%M:%S)"
