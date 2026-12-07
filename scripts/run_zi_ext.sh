#!/bin/bash
# Third cell of the 2x2: softmax gating + recommended sampling (:zi), same mission.
#   :latest = softmax + old sampling   -> +80, real tool calls
#   :sg     = sigmoid + recommended    -> no tools at all, text with invented sizes
#   :zi     = softmax + recommended    -> this run isolates temperature from gating
set -u
LOG=/root/zi_ext.log
: > "$LOG"
rm -f /root/one_zi-ext.done /root/one_zi-ext.log
bash /root/run_one.sh glm-4.7-flash-cyber:zi /root/m4_testaspnet.txt zi-ext 420 >>"$LOG" 2>&1
sid=$(awk -F= '/^SID=/{print $2}' /root/one_zi-ext.log 2>/dev/null | tail -1)
echo "== zi-ext sid=$sid" | tee -a "$LOG"
if [ -n "$sid" ]; then
  echo "tool parts: $(sqlite3 /root/.local/share/cyberstrike/cyberstrike.db \
    "select count(*) from part where session_id='$sid' and json_extract(data,'\$.type')='tool'")" | tee -a "$LOG"
  python3 /root/mission_score_v2.py "$sid" --host 127.0.0.1 --host testaspnet.vulnweb.com \
    --json /root/evidence/zi_ext.json 2>&1 | tail -12 | tee -a "$LOG"
fi
touch /root/zi_ext.done
echo ZI_EXT_OK | tee -a "$LOG"
