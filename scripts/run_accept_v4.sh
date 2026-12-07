#!/bin/bash
set -u
LOG=/root/accept-v4.log
exec >"$LOG" 2>&1
set -x
SID=$(python3 /root/new_session.py 4096 accept-v4)
echo "SID=$SID"
sed "s/__SID__/$SID/g" /root/mission-v4.txt > /tmp/m-$SID.txt
set +x
bash /root/mission_run.sh "$SID" glm-4.7-flash-ft:v4 /tmp/m-$SID.txt
set -x
echo "=== REPORTS ==="
sqlite3 -header -line /root/.local/share/cyberstrike/cyberstrike.db \
  "select id,severity,title,cvss from vulnerability order by time_created desc limit 5;"
echo "=== EVAL"
python3 /root/eval_protocol.py glm-4.7-flash-ft:v4 /root/eval-v4.json
touch /root/accept-v4.done
