#!/bin/bash
# Слияние адаптера v46 с базой и сборка тега ollama glm-4.7-flash-ft:v46.
set -u
export ADAPTER_DIR=/root/train/v46-lora
export OUT_DIR=/root/merge/v46
export DONE_FILE=/root/merge/v46.merge.done
rm -rf "$OUT_DIR" "$DONE_FILE" /root/v46.done /root/v46.fail
: > /root/merge_v46.log
python3 /root/merge_lora.py >> /root/merge_v46.log 2>&1
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "MERGE_FAIL $rc" >> /root/merge_v46.log
  exit 1
fi
echo "MERGE_OK" >> /root/merge_v46.log
bash /root/run_merge_build.sh v46 glm-4.7-flash-ft:v46
