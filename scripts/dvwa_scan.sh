#!/bin/bash
# dvwa_scan.sh — прогон модели по DVWA: сессия -> прескан -> миссия -> сводка.
#
#   dvwa_scan.sh <base_url> <level> [model] [tag] [timeout] [--dry-run] [--force]
#
# Отличие от scan_site2.sh: сессия создаётся ДО прескана, поэтому улики
# попадают в ту же сессию, в которой работает модель. В scan_site2.sh прескан
# шёл до создания сессии и писал улики в предыдущую — гейт evidence_ids видел
# их, но принадлежность сессии не проверял.
set -u

BASE=""; LEVEL="low"; MODEL="glm-4.7-flash-cyber:latest"; TAG=""; TO="1500"; DRY=0; FORCE=0
POS=()
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --force)   FORCE=1 ;;
    *)         POS+=("$a") ;;
  esac
done
BASE="${POS[0]:-}"
[ -n "${POS[1]:-}" ] && LEVEL="${POS[1]}"
[ -n "${POS[2]:-}" ] && MODEL="${POS[2]}"
[ -n "${POS[3]:-}" ] && TAG="${POS[3]}"
[ -n "${POS[4]:-}" ] && TO="${POS[4]}"

[ -z "$BASE" ] && { echo "usage: dvwa_scan.sh <base_url> <level> [model] [tag] [timeout] [--dry-run]"; exit 2; }
case "$BASE" in
  http://*|https://*) : ;;
  *) BASE="http://$BASE" ;;
esac
BASE="${BASE%/}"

HOST=$(python3 - "$BASE" <<'PY'
import sys
from urllib.parse import urlsplit
print(urlsplit(sys.argv[1]).hostname or "")
PY
)
[ -z "$HOST" ] && { echo "ERROR: не удалось выделить хост из '$BASE'"; exit 2; }

[ -z "$TAG" ] && TAG="dvwa${LEVEL}$(date -u +%m%d-%H%M)"
TAG=$(printf '%s' "$TAG" | tr -c 'a-zA-Z0-9_-' '-')

TPL=/root/dvwa_scan_tpl.txt
[ -f "$TPL" ] || { echo "ERROR: нет шаблона $TPL"; exit 2; }

RUNNING=$(( $(ps -ef | grep -c "[m]ission_run.sh") + $(ps -ef | grep -c "[r]un_one.sh") ))
if [ "$RUNNING" -gt 0 ] && [ "$FORCE" != "1" ]; then
  echo "REFUSED: уже идёт миссия (mission_run/run_one x$RUNNING)."
  exit 4
fi

mkdir -p /root/missions
PROMPT="/root/missions/${TAG}.txt"
SCOPE="/root/missions/${TAG}.scope"
PJ="/root/missions/${TAG}_prescan.json"
PT="/root/missions/${TAG}_prescan.txt"

echo "BASE=$BASE"
echo "HOST=$HOST"
echo "LEVEL=$LEVEL"
echo "MODEL=$MODEL"
echo "TAG=$TAG"
echo "TIMEOUT=$TO"

# 1. Сессия миссии — ДО прескана, чтобы улики легли в неё.
SID=$(python3 /root/new_session.py 4096 "dvwa-$TAG" | tr -dc 'A-Za-z0-9_\n' | tail -1)
if [ -z "$SID" ]; then
  echo "ERROR: не удалось создать сессию панели"
  exit 3
fi
echo "$SID" > /root/current_sid.txt
printf '%s\n' "$HOST" > "$SCOPE"
cp "$SCOPE" /root/scope_allow.txt
echo "SID=$SID"
echo "SCOPE=$(tr '\n' ' ' < "$SCOPE")"

# 2. Прескан в этой же сессии.
echo "--- прескан DVWA (детерминированно, без модели) ---"
timeout 900 python3 /root/dvwa_prescan.py --base "$BASE" --level "$LEVEL" \
  --session "$SID" --json-out "$PJ" > "$PT" 2>&1
RC=$?
echo "prescan rc=$RC, вывод: $PT"
if [ "$RC" != "0" ]; then
  echo "ERROR: прескан не отработал, миссию не запускаю"
  tail -15 "$PT"
  exit 5
fi

# 3. Промпт: находки и payload из прескана.
python3 - "$PT" "$TPL" "$PROMPT" "$BASE" "$HOST" "$LEVEL" "$SID" <<'PY'
import json, sys
pt, tpl, out, url, host, level, sid = sys.argv[1:8]
raw = open(pt, encoding="utf-8").read()

start = raw.find("FINDINGS")
pay_at = raw.find("REGISTRATION_PAYLOAD")
findings = raw[start:pay_at].strip() if start >= 0 and pay_at > start else "(нет блока FINDINGS)"

payload = "[]"
if pay_at >= 0:
    block = raw[pay_at + len("REGISTRATION_PAYLOAD"):].strip()
    block = block[block.find("[") if "[" in block else 0:]
    try:
        arr = json.loads(block)
        payload = json.dumps(arr, ensure_ascii=False, indent=2)
    except Exception:
        payload = block[:12000]

s = (open(tpl, encoding="utf-8").read()
     .replace("__URL__", url).replace("__HOST__", host)
     .replace("__LEVEL__", level).replace("__SID__", sid)
     .replace("__FINDINGS__", findings).replace("__PAYLOAD__", payload))
open(out, "w", encoding="utf-8").write(s)
print("промпт:", out, len(s), "Б; payload:", len(payload), "Б")
PY

echo "PROMPT=$PROMPT"

if [ "$DRY" = "1" ]; then
  echo "--- DRY RUN: миссия не запускалась ---"
  exit 0
fi

# 4. Миссия в той же сессии.
exec /root/mission_run.sh "$SID" "$MODEL" "$PROMPT" ollama-local
