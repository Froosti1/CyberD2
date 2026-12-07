#!/bin/bash
# Слияние адаптера v48 (117 траекторий) и сборка тега ollama.
set -u
export ADAPTER_DIR=/root/train/v48-lora
export OUT_DIR=/root/merge/v48
export DONE_FILE=/root/merge/v48.merge.done
rm -rf "$OUT_DIR" "$DONE_FILE" /root/v48.done /root/v48.fail
: > /root/merge_v48.log
python3 /root/merge_lora.py >> /root/merge_v48.log 2>&1
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "MERGE_FAIL $rc" >> /root/merge_v48.log
  exit 1
fi
echo "MERGE_OK" >> /root/merge_v48.log
bash /root/run_merge_build.sh v48 glm-4.7-flash-ft:v48
