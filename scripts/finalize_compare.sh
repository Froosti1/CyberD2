#!/bin/bash
# Ждёт завершения замеров post_v45 (ALL_DONE) и собирает сравнение.
# Запускается в фоне: сессия агента не держится.
set -u
OUT=/root/post_v45
LOG="$OUT/driver.log"
REP=/root/COMPARE-v45-2026-12-03.md
echo "FINALIZER_WAIT $(date -u)" >> "$LOG"

for i in $(seq 1 900); do
  grep -q "ALL_DONE" "$LOG" 2>/dev/null && break
  sleep 60
done
if ! grep -q "ALL_DONE" "$LOG" 2>/dev/null; then
  echo "FINALIZER_TIMEOUT $(date -u)" >> "$LOG"
  exit 1
fi

systemctl start ollama 2>/dev/null
sleep 8

echo "FINALIZER_BUILD $(date -u)" >> "$LOG"
python3 /root/compare_models.py --out "$REP" >> "$LOG" 2>&1

{
  echo ""
  echo "## Состояние стенда на момент сборки"
  echo ""
  echo "- время: $(date -u)"
  echo "- сервисы: ollama=$(systemctl is-active ollama) cyberstrike=$(systemctl is-active cyberstrike) shim=$(systemctl is-active llm-shim-ollama)"
  echo ""
  echo '```'
  ollama list 2>/dev/null | head -12
  echo '```'
  echo ""
  echo "## Логи замеров"
  echo ""
  for f in "$OUT"/strict_*.log "$OUT"/probe_*.log; do
    [ -f "$f" ] || continue
    echo "- \`$(basename "$f")\`: $(tail -2 "$f" | tr '\n' ' ' | cut -c1-180)"
  done
} >> "$REP"

echo "FINALIZER_DONE $(date -u) -> $REP" >> "$LOG"
