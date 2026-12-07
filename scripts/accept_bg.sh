#!/bin/bash
# Detached acceptance run: survives SSH disconnects, writes both log and markers.
#   accept_bg.sh <model> <tag>
set -u
MODEL="${1:-glm-4.7-flash-ft:v13}"
TAG="${2:-v13}"
LOG="/root/accept_${TAG}.log"
DONE="/root/accept_${TAG}.done"

rm -f "$DONE"
{
  echo "MODEL=$MODEL TAG=$TAG START=$(date +%H:%M:%S)"
  bash /root/run_test2.sh "$MODEL" /root/mission-a2.txt /root/mission-b.txt 200 400
  echo "EXIT=$? END=$(date +%H:%M:%S)"
} >"$LOG" 2>&1
touch "$DONE"
