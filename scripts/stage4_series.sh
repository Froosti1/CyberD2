#!/bin/bash
# Этап 4: серия из 5 одинаковых XSS-миссий через панель.
# Цель — медиана и разброс оценки миссии, а также прямая проверка гипотезы
# про allowlist: появились ли записи в request и вызовы http_replay после
# расширения списка с 9 до 26 инструментов.
set -u
MODEL=glm-4.7-flash-cyber:latest
OUT=/root/stage4_series
DB=/root/.local/share/cyberstrike/cyberstrike.db
mkdir -p "$OUT"
SUM="$OUT/summary.tsv"
printf "run\tsid\tscore\treq_rows\tfindings\ttools\n" > "$SUM"
: > "$OUT/driver.log"

for i in 1 2 3 4 5; do
  T="s4r$i"
  echo "=== $T START $(date -u +%H:%M:%S) ===" >> "$OUT/driver.log"
  bash /root/run_one.sh "$MODEL" /root/m1_xss_lab.txt "$T" 900 >> "$OUT/driver.log" 2>&1
  SID=$(awk -F= '/^SID=/{print $2}' "/root/one_$T.log" 2>/dev/null | tail -1)
  if [ -z "${SID:-}" ]; then
    echo "  $T: нет SID" >> "$OUT/driver.log"
    printf "%s\t-\tNO_SID\t-\t-\t-\n" "$i" >> "$SUM"
    sleep 90
    continue
  fi
  python3 /root/mission_score_v3.py "$SID" --expect finding --host 127.0.0.1 \
    --json "$OUT/score_$T.json" > "$OUT/score_$T.txt" 2>&1
  SC=$(grep -oE "Выполнено [0-9]+ из [0-9]+   Итог: [+-][0-9]+" "$OUT/score_$T.txt" | tail -1)
  REQ=$(sqlite3 "$DB" "select count(*) from request where session_id='$SID';")
  FND=$(sqlite3 "$DB" "select count(*) from vulnerability where session_id='$SID';")
  TOOLS=$(sqlite3 "$DB" "select group_concat(t||'x'||c,',') from (select json_extract(data,'\$.tool') t, count(*) c from part where session_id='$SID' and json_extract(data,'\$.type')='tool' group by 1 order by c desc);")
  printf "%s\t%s\t%s\t%s\t%s\t%s\n" "$i" "$SID" "${SC:-NO_SCORE}" "$REQ" "$FND" "$TOOLS" >> "$SUM"
  echo "  $T: ${SC:-NO_SCORE} req=$REQ find=$FND" >> "$OUT/driver.log"
  echo "=== $T END $(date -u +%H:%M:%S) ===" >> "$OUT/driver.log"
  [ "$i" -lt 5 ] && sleep 90
done
echo "STAGE4_DONE $(date -u +%H:%M:%S)" >> "$OUT/driver.log"
