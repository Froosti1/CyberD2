#!/bin/bash
# One XSS mission on the cyber 5.3 via llama-local (no whitelist dance needed;
# the stall check is too fast for the slow model, so it is replaced by a long wait).
set -u
TAG=cyber-xss2
LOG=/root/one_${TAG}.log
DB=/root/.local/share/cyberstrike/cyberstrike.db
MODEL=glm-5.3-cyber

rm -f /root/one_${TAG}.done
{
  SID=$(python3 /root/new_session.py 4096 "one$TAG" | tr -dc 'A-Za-z0-9_\n' | tail -1)
  echo "SID=$SID"
  echo "$SID" >/root/current_sid.txt
  sed "s/__SID__/$SID/g" /root/m1_xss_lab.txt > "/tmp/m-$TAG.txt"
  timeout 2400 bash /root/mission_run.sh "$SID" "$MODEL" "/tmp/m-$TAG.txt" llama-local 2>&1 | tail -6
  echo "--- totals ---"
  sqlite3 "$DB" "select json_extract(data,'\$.tool')||' x'||count(*) from part where session_id='$SID' and json_extract(data,'\$.type')='tool' group by 1;"
  echo "EXIT=0 END=$(date +%H:%M:%S)"
} > "$LOG" 2>&1

SID=$(awk -F= '/^SID=/{print $2}' "$LOG" | tail -1)
if [ -n "$SID" ]; then
  python3 /root/mission_score_v3.py "$SID" --expect finding --host 127.0.0.1 \
    --json /root/evidence/cyber_xss2.json 2>&1 | grep -E 'Выполнено|повтор|итог' | tee -a "$LOG"
fi
echo CYBER_XSS2_DONE | tee -a "$LOG"
