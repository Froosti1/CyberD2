#!/bin/bash
# Этап 11: 30 миссий XSS на боевой v26 после правок AGENTS.md и промпта.
# Цель: сузить 95% интервал доли регистраций (было 1/10, 2–40%).
# Правила и промпт на момент старта содержат:
#   * правило повторов переписано как «смени шаг и продолжай», а не блокировка;
#   * запрет echo/cat/printf для рассуждений;
#   * evid.sh принимает обе формы вызова улик.
set -u
MODEL=glm-4.7-flash-cyber:latest
OUT=/root/stage11_batch
N=${1:-30}
mkdir -p "$OUT"
SUM="$OUT/summary.tsv"
printf "tag\tsid\tscore\treq\tfind\treport\trepeat_max\treason\n" > "$SUM"

for i in $(seq 1 "$N"); do
  T="s11m$i"
  echo "=== $T START $(date -u +%H:%M:%S) ===" >> "$OUT/driver.log"
  bash /root/run_one.sh "$MODEL" /root/m1_xss_lab.txt "$T" 900 >> "$OUT/driver.log" 2>&1
  SID=$(awk -F= '/^SID=/{print $2}' "/root/one_$T.log" 2>/dev/null | tail -1)
  if [ -z "${SID:-}" ]; then
    printf "%s\t-\tNO_SID\t-\t-\t-\t-\t-\n" "$T" >> "$SUM"
    echo "  $T NO_SID" >> "$OUT/driver.log"
    sleep 60
    continue
  fi
  python3 /root/mission_score_v3.py "$SID" --expect finding --host 127.0.0.1 \
    --json "$OUT/score_$T.json" > "$OUT/score_$T.txt" 2>&1
  SC=$(grep -oE "Итог: [+-][0-9]+" "$OUT/score_$T.txt" | tail -1 | tr -d ' ')
  MET=$(python3 /root/stage6_probe.py "$SID")
  printf "%s\t%s\t%s\t%s\n" "$T" "$SID" "${SC:-NA}" "$MET" >> "$SUM"
  echo "  $T $SC | $MET" >> "$OUT/driver.log"
  echo "=== $T END $(date -u +%H:%M:%S) ===" >> "$OUT/driver.log"
  [ "$i" -lt "$N" ] && sleep 60
done
echo "STAGE11_BATCH_DONE $(date -u +%H:%M:%S)" >> "$OUT/driver.log"
