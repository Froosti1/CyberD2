#!/bin/bash
# scan_site2.sh — режим «дай только сайт», версия 2 (прескан до модели).
#
#   scan_site2.sh <url> [model] [tag] [timeout] [--dry-run] [--force]
#
# Отличие от v1: раннер сам выполняет site_prescan.py, извлекает находки и
# готовый REGISTRATION_PAYLOAD и вкладывает их в промпт. Модели остаётся
# ровно два действия: report_vulnerability и текстовый итог. Свободного
# дрейфа в собственные проверки нет — все факты уже собраны детерминированно.
set -u

URL=""; MODEL="glm-4.7-flash-cyber:latest"; TAG=""; TO="900"; DRY=0; FORCE=0
POS=()
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --force)   FORCE=1 ;;
    *)         POS+=("$a") ;;
  esac
done
URL="${POS[0]:-}"
[ -n "${POS[1]:-}" ] && MODEL="${POS[1]}"
[ -n "${POS[2]:-}" ] && TAG="${POS[2]}"
[ -n "${POS[3]:-}" ] && TO="${POS[3]}"

[ -z "$URL" ] && { echo "usage: scan_site2.sh <url> [model] [tag] [timeout] [--dry-run] [--force]"; exit 2; }

case "$URL" in
  http://*|https://*) : ;;
  *) URL="https://$URL" ;;
esac
URL="${URL%/}"

HOST=$(python3 - "$URL" <<'PY'
import sys
from urllib.parse import urlsplit
print(urlsplit(sys.argv[1]).hostname or "")
PY
)
[ -z "$HOST" ] && { echo "ERROR: не удалось выделить хост из '$URL'"; exit 2; }

[ -z "$TAG" ] && TAG="site$(date -u +%m%d-%H%M)"
TAG=$(printf '%s' "$TAG" | tr -c 'a-zA-Z0-9_-' '-')

TPL=/root/site_scan_tpl2.txt
[ -f "$TPL" ] || { echo "ERROR: нет шаблона $TPL"; exit 2; }

RUNNING=$(ps -ef | grep -c "[r]un_one.sh")
if [ "$RUNNING" -gt 0 ] && [ "$FORCE" != "1" ]; then
  echo "REFUSED: уже идёт миссия (run_one.sh x$RUNNING)."
  exit 4
fi

mkdir -p /root/missions
PROMPT="/root/missions/${TAG}.txt"
SCOPE="/root/missions/${TAG}.scope"
PJ="/root/missions/${TAG}_prescan.json"
PT="/root/missions/${TAG}_prescan.txt"

echo "URL=$URL"
echo "HOST=$HOST"
echo "MODEL=$MODEL"
echo "TAG=$TAG"
echo "TIMEOUT=$TO"

printf '%s\n' "$HOST" > "$SCOPE"

echo "--- прескан (детерминированно, без модели) ---"
timeout 300 python3 /root/site_prescan.py "$URL" --json-out "$PJ" --evidence 1 > "$PT" 2>&1
RC=$?
echo "prescan rc=$RC, вывод: $PT"
if [ "$RC" != "0" ]; then
  echo "ERROR: прескан не отработал, миссию не запускаю"; tail -15 "$PT"; exit 5
fi

python3 - "$PT" "$TPL" "$PROMPT" "$URL" "$HOST" <<'PY'
import json, sys
pt, tpl, out, url, host = sys.argv[1:6]
raw = open(pt, encoding="utf-8").read()

# блок находок: от строки FINDINGS до REGISTRATION_PAYLOAD
start = raw.find("FINDINGS")
pay_at = raw.find("REGISTRATION_PAYLOAD")
findings = raw[start:pay_at].strip() if start >= 0 and pay_at > start else "(нет блока FINDINGS)"
if not findings:
    findings = "(находок нет)"

payload = "[]"
if pay_at >= 0:
    block = raw[pay_at + len("REGISTRATION_PAYLOAD"):].strip()
    block = block[block.find("[") if "[" in block else 0:]
    try:
        arr = json.loads(block)
        payload = json.dumps([arr[0]], ensure_ascii=False, indent=2) if arr else "[]"
    except Exception:
        payload = block[:4000]

s = open(tpl, encoding="utf-8").read()
s = (s.replace("__URL__", url).replace("__HOST__", host)
      .replace("__FINDINGS__", findings).replace("__PAYLOAD__", payload))
open(out, "w", encoding="utf-8").write(s)
print("промпт:", out, len(s), "Б; payload:", len(payload), "Б")
PY

echo "PROMPT=$PROMPT"
echo "SCOPE=$(cat "$SCOPE")"

if [ "$DRY" = "1" ]; then
  echo "--- DRY RUN: миссия не запускалась ---"
  exit 0
fi

exec /root/run_one.sh "$MODEL" "$PROMPT" "$TAG" "$TO"
