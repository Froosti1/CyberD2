#!/bin/bash
# cs-run.sh <prompt-file> — запускает один прогон агента и печатает метрики
set -uo pipefail
BASE=http://127.0.0.1:4096
DB=/root/.local/share/cyberstrike/cyberstrike.db
PF="${1:?usage: cs-run.sh <prompt-file>}"
MODEL="${CS_MODEL:-qwen-cyber-27b:latest}"

SID=$(curl -s -m 20 -X POST "$BASE/session" -H 'Content-Type: application/json' -d '{}' \
      | python3 -c 'import sys,json;print(json.load(sys.stdin).get("id",""))')
[ -n "$SID" ] || { echo "FAIL: session create"; exit 1; }
echo "session=$SID"
T0=$(date +%s)

python3 - "$PF" "$MODEL" > /tmp/body.json <<'PY'
import json,sys
p=open(sys.argv[1]).read()
json.dump({"model":{"providerID":"ollama","modelID":sys.argv[2]},
           "agent":"cyberstrike",
           "parts":[{"type":"text","text":p}]}, sys.stdout)
PY

CODE=$(curl -s -m 40 -o /tmp/prompt.resp -w '%{http_code}' -X POST "$BASE/session/$SID/prompt_async" \
       -H 'Content-Type: application/json' -d @/tmp/body.json)
echo "prompt_async=$CODE"
[ "$CODE" = "204" ] || { echo "FAIL body:"; head -c 400 /tmp/prompt.resp; exit 1; }

# ждём завершения: последнее assistant-сообщение с time.completed
for i in $(seq 1 480); do
  DONE=$(sqlite3 "$DB" "select json_extract(data,'\$.time.completed') from message where session_id='$SID' and json_extract(data,'\$.role')='assistant' order by time_created desc limit 1;" 2>/dev/null)
  if [ -n "$DONE" ] && [ "$DONE" != "" ]; then break; fi
  sleep 5
done
T1=$(date +%s)
echo "duration=$((T1-T0))s"

echo
echo "=== ЧАСТИ ==="
sqlite3 "$DB" "select datetime(time_created/1000,'unixepoch','localtime')||' | '||json_extract(data,'\$.type')||' | '||coalesce(json_extract(data,'\$.tool'),'')||' | '||substr(replace(coalesce(json_extract(data,'\$.state.input'),json_extract(data,'\$.text'),json_extract(data,'\$.state.output'),''),char(10),' '),1,150) from part where session_id='$SID' order by time_created asc;" 2>&1

echo
echo "=== ИНСТРУМЕНТЫ ==="
sqlite3 "$DB" "select coalesce(json_extract(data,'\$.tool'),'text')||' x'||count(*) from part where session_id='$SID' group by json_extract(data,'\$.tool') order by count(*) desc;" 2>&1

echo
echo "=== ТОКЕНЫ (журнал) ==="
journalctl -u cyberstrike --since "@$T0" --no-pager 2>/dev/null | grep -E "sessionID=$SID.*(usage|cancel)" | sed -E 's/.*(input=[0-9]+ output=[0-9]+[^ ]*).*contextLimit=([0-9]+) utilization=([0-9]+).*/  \1 ctxLimit=\2 util=\3%/' | head -20

echo
echo "=== НАХОДКИ ==="
sqlite3 "$DB" "select id||' | '||substr(json_extract(data,'\$.title'),1,60)||' | sev='||json_extract(data,'\$.severity')||' | status='||json_extract(data,'\$.status') from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability';" 2>&1
echo "SID=$SID" > /root/p0-last-sid
