#!/bin/bash
# scan_site.sh — режим «дай только сайт».
#
#   scan_site.sh <url> [model] [tag] [timeout] [--dry-run] [--force]
#
# Что делает: нормализует URL, выводит хост, рендерит универсальный шаблон
# /root/site_scan_tpl.txt в /root/missions/site_<tag>.txt, кладёт рядом
# site_<tag>.scope с одним хостом (его читает scope-гейт шима через run_one.sh)
# и запускает обычную миссию run_one.sh. Оператору достаточно URL.
#
# --dry-run  только собрать промпт и scope, миссию не запускать.
# --force    запустить, даже если уже идёт другая миссия (перезапишет
#            /root/scope_allow.txt и /root/current_sid.txt — так делать нельзя).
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

if [ -z "$URL" ]; then
  echo "usage: scan_site.sh <url> [model] [tag] [timeout] [--dry-run] [--force]"
  exit 2
fi

# normalize
case "$URL" in
  http://*|https://*) : ;;
  *) URL="https://$URL" ;;
esac
URL="${URL%/}"

HOST=$(python3 - "$URL" <<'PY'
import sys
from urllib.parse import urlsplit
u = urlsplit(sys.argv[1])
h = u.hostname or ""
print(h)
PY
)
if [ -z "$HOST" ]; then
  echo "ERROR: не удалось выделить хост из '$URL'"
  exit 2
fi

if [ -z "$TAG" ]; then
  TAG="site$(date -u +%m%d-%H%M)"
fi
TAG=$(printf '%s' "$TAG" | tr -c 'a-zA-Z0-9_-' '-')

TPL=/root/site_scan_tpl.txt
[ -f "$TPL" ] || { echo "ERROR: нет шаблона $TPL"; exit 2; }

mkdir -p /root/missions
PROMPT="/root/missions/${TAG}.txt"
SCOPE="/root/missions/${TAG}.scope"

# __SID__ подставляет сам run_one.sh в момент старта — здесь его не трогаем.
EVID="${SCAN_EVIDENCE:-1}"
python3 - "$TPL" "$PROMPT" "$URL" "$HOST" "$EVID" <<'PY'
import sys
tpl, out, url, host, evid = sys.argv[1:6]
s = open(tpl, encoding="utf-8").read()
s = s.replace("__URL__", url).replace("__HOST__", host).replace("__EVID__", evid)
open(out, "w", encoding="utf-8").write(s)
PY
printf '%s\n' "$HOST" > "$SCOPE"

echo "URL=$URL"
echo "HOST=$HOST"
echo "MODEL=$MODEL"
echo "TAG=$TAG"
echo "PROMPT=$PROMPT"
echo "SCOPE=$(cat "$SCOPE")"
echo "TIMEOUT=$TO"
echo "EVIDENCE=$EVID"

if [ "$DRY" = "1" ]; then
  echo "--- DRY RUN: миссия не запускалась ---"
  exit 0
fi

RUNNING=$(ps -ef | grep -c "[r]un_one.sh")
if [ "$RUNNING" -gt 0 ] && [ "$FORCE" != "1" ]; then
  echo "REFUSED: уже идёт миссия (run_one.sh x$RUNNING)."
  echo "Она делит /root/scope_allow.txt и /root/current_sid.txt — параллельный запуск"
  echo "с другим хостом сломает обе. Дождись конца или запусти с --force."
  exit 4
fi

exec /root/run_one.sh "$MODEL" "$PROMPT" "$TAG" "$TO"
