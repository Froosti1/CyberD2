#!/bin/bash
# cs-agent.sh <session-id> <prompt-file> [model]
set -uo pipefail
BASE=http://127.0.0.1:4096
DB=/root/.local/share/cyberstrike/cyberstrike.db
SID="${1:?session id}"
PF="${2:?prompt file}"
MODEL="${3:-qwen-cyber-27b:latest}"

echo "session=$SID model=$MODEL"

python3 - "$PF" "$MODEL" > /tmp/body.json <<'PY'
import json,sys
json.dump({"model":{"providerID":"ollama","modelID":sys.argv[2]},
           "agent":"cyberstrike",
           "parts":[{"type":"text","text":open(sys.argv[1]).read()}]}, sys.stdout)
PY

T0=$(date +%s)
CODE=$(curl -s -m 60 -o /tmp/send.out -w '%{http_code}' \
  -X POST "http://127.0.0.1:8099/api/$1" 2>/dev/null)
# (заглушка не используется)
CODE=$(curl -s -m 60 -o /tmp/send.out -w '%{http_code}' \
  -X POST "http://127.0.0.1:4096/session/$1/message" \
  -H 'Content-Type: application/json' -d @/tmp/prompt.json 2>/dev/null)

echo "--- отправка через prompt API ---"
python3 - "$PF" "$MODEL" > /tmp/pa.json <<'PY'
import json,sys
json.dump({"model":{"providerID":"ollama","modelID":sys.argv[2]},
           "agent":"cyberstrike",
           "parts":[{"type":"text","text":open(sys.argv[1]).read()}]}, open('/tmp/pa.json','w'))
PY
PC=$(curl -s -m 60 -o /tmp/pa.out -w '%{http_code}' -X POST \
  "http://127.0.0.1:4096/session/$1/prompt_async" \
  -H 'Content-Type: application/json' -d @/tmp/pa.json)
echo "prompt_async=$PC"
if [ "$PC" != "204" ]; then echo "ОТКАЗ:"; head -c 500 /tmp/pa.out; exit 1; fi

echo "--- ждём завершения ---"
for i in $(seq 1 200); do
  DONE=$(sqlite3 "$DB" "select json_extract(data,'\$.time.completed') from message where session_id='$1' and json_extract(data,'\$.role')='assistant' order by time_created desc limit 1;" 2>/dev/null)
  if [ -n "$DONE" ]; then echo "  готово за $((i*5))s"; break; fi
  sleep 5
done
echo "duration=$(( $(date +%s) - T0 ))s"

echo
echo "=== ВЫЗОВЫ ИНСТРУМЕНТОВ ==="
sqlite3 "$DB" "select coalesce(json_extract(data,'\$.tool'),'text')||' x'||count(*) from part where session_id='$1' group by 1;" 2>&1

echo
echo "=== ОТВЕТЫ http_replay ==="
sqlite3 "$DB" "select substr(coalesce(json_extract(data,'\$.state.output'),'?'),1,400)||char(10)||'---' from part where session_id='$1' and json_extract(data,'\$.tool')='http_replay' order by time_created limit 6;" 2>&1

echo
echo "=== ОТЧЁТЫ ==="
sqlite3 "$DB" "select substr(coalesce(json_extract(data,'\$.state.output'),'?'),1,300)||char(10)||'---' from part where session_id='$1' and json_extract(data,'\$.tool')='report_vulnerability' order by time_created limit 4;" 2>&1

echo
echo "=== ТРИАЖ ==="
sqlite3 "$DB" "select substr(coalesce(json_extract(data,'\$.state.output'),'?'),1,300)||char(10)||'---' from part where session_id='$1' and json_extract(data,'\$.tool')='triage_vulnerability' order by time_created limit 4;" 2>&1

echo
echo "=== НАХОДКИ ==="
sqlite3 "$DB" "select id||' | '||severity||' | '||status||' | '||substr(title,1,60)||' | evid='||coalesce(evidence_request_ids,'-') from vulnerability where session_id='$1';" 2>&1

echo
echo "=== КАЧЕСТВО ДОКАЗАТЕЛЬСТВ НАХОДОК ==="
sqlite3 "$DB" "select '  '||r.id||' status='||coalesce(r.response_status,-1)||' size='||coalesce(r.response_size,-1)||' body='||case when coalesce(length(r.processed_response),0)>0 then length(r.processed_response)||'Б' else 'НЕТ' end from request r where r.id in (select value from json_each((select evidence_request_ids from vulnerability where session_id='$1' limit 1)));" 2>&1

echo
echo "=== ТОКЕНЫ ==="
journalctl -u cyberstrike --since "@$T0" --no-pager 2>/dev/null | grep "sessionID=$1" | grep -oE 'input=[0-9]+ output=[0-9]+|utilization=[0-9]+' | tail -12
