#!/bin/bash
# Одна контрольная миссия после патча этапа 5: проверка RULE-ENDING
# (нет шаблонной концовки, есть вызов report_vulnerability при готовых уликах).
set -u
MODEL=glm-4.7-flash-cyber:latest
OUT=/root/stage5_mission4
mkdir -p "$OUT"
T=s5m4
echo "=== $T START $(date -u +%H:%M:%S) ===" >> "$OUT/driver.log"
bash /root/run_one.sh "$MODEL" /root/m1_xss_lab.txt "$T" 900 >> "$OUT/driver.log" 2>&1
SID=$(awk -F= '/^SID=/{print $2}' "/root/one_$T.log" 2>/dev/null | tail -1)
[ -z "${SID:-}" ] && { echo "NO_SID" >> "$OUT/driver.log"; exit 1; }
python3 /root/mission_score_v3.py "$SID" --expect finding --host 127.0.0.1 \
  --json "$OUT/score.json" > "$OUT/score.txt" 2>&1
REQ=$(sqlite3 /root/.local/share/cyberstrike/cyberstrike.db "select count(*) from request where session_id='$SID';")
FND=$(sqlite3 /root/.local/share/cyberstrike/cyberstrike.db "select count(*) from vulnerability where session_id='$SID';")
REP=$(sqlite3 /root/.local/share/cyberstrike/cyberstrike.db "select count(*) from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability';")
TOOLS=$(sqlite3 /root/.local/share/cyberstrike/cyberstrike.db "select group_concat(t||'x'||c,',') from (select json_extract(data,'\$.tool') t, count(*) c from part where session_id='$SID' and json_extract(data,'\$.type')='tool' group by 1 order by c desc);")
echo "SID=$SID REQ=$REQ FND=$FND REP=$REP TOOLS=$TOOLS" >> "$OUT/driver.log"
echo "STAGE5_MISSION_DONE $(date -u +%H:%M:%S)" >> "$OUT/driver.log"
