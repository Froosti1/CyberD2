#!/bin/bash
# One XSS mission on the cyber 5.3 via the llama-local provider.
set -u
TAG=cyber-xss
LOG=/root/one_${TAG}.log
WL=/root/.config/cyberstrike/models.whitelist
BAK="$WL.bak-cyber"
DB=/root/.local/share/cyberstrike/cyberstrike.db
MODEL=glm-5.3-cyber

cp -a "$WL" "$BAK"
grep -q "^$MODEL|" "$WL" || echo "$MODEL|GLM-5.3 Cyber (тест)|32768|8192" >> "$WL"
python3 /root/sync_models.py --restart >> "$LOG" 2>&1
sleep 8

rm -f /root/one_${TAG}.done
{
  SID=$(python3 /root/new_session.py 4096 "one$TAG" | tr -dc 'A-Za-z0-9_\n' | tail -1)
  echo "SID=$SID"
  echo "$SID" >/root/current_sid.txt
  sed "s/__SID__/$SID/g" /root/m1_xss_lab.txt > "/tmp/m-$TAG.txt"
  timeout 1500 bash /root/mission_run.sh "$SID" "$MODEL" "/tmp/m-$TAG.txt" llama-local 2>&1 | tail -6
  echo "--- totals ---"
  sqlite3 "$DB" "select json_extract(data,'\$.tool')||' x'||count(*) from part where session_id='$SID' and json_extract(data,'\$.type')='tool' group by 1;"
  echo "EXIT=0 END=$(date +%H:%M:%S)"
} > "$LOG" 2>&1

SID=$(awk -F= '/^SID=/{print $2}' "$LOG" | tail -1)
if [ -n "$SID" ]; then
  python3 /root/mission_score_v3.py "$SID" --expect finding --host 127.0.0.1 \
    --json /root/evidence/cyber_xss.json 2>&1 | grep -E 'Выполнено|повтор|итог' | tee -a "$LOG"
fi

cp -a "$BAK" "$WL"
python3 /root/sync_models.py --restart >> "$LOG" 2>&1
echo CYBER_XSS_DONE | tee -a "$LOG"
