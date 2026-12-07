#!/bin/bash
# Слияние адаптера v47 (траектории с tool_calls) и сборка тега ollama.
set -u
export ADAPTER_DIR=/root/train/v47-lora
export OUT_DIR=/root/merge/v47
export DONE_FILE=/root/merge/v47.merge.done
rm -rf "$OUT_DIR" "$DONE_FILE" /root/v47.done /root/v47.fail
: > /root/merge_v47.log
python3 /root/merge_lora.py >> /root/merge_v47.log 2>&1
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "MERGE_FAIL $rc" >> /root/merge_v47.log
  exit 1
fi
echo "MERGE_OK" >> /root/merge_v47.log
bash /root/run_merge_build.sh v47 glm-4.7-flash-ft:v47
