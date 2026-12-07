#!/bin/bash
# mission_run.sh <session-id> <modelID> <prompt-file> [provider]
set -uo pipefail
SID="${1:?session}"; MODEL="${2:?model}"; PF="${3:?prompt}"; PROV="${4:-ollama-local}"
BASE=http://127.0.0.1:4096
DB=/root/.local/share/cyberstrike/cyberstrike.db
OUT=/root/mission-$SID.log

python3 - "$PF" "$MODEL" "$PROV" > /tmp/body.json <<'PY'
import json, sys
json.dump({"model": {"providerID": sys.argv[3], "modelID": sys.argv[2]},
           "agent": "cyberstrike",
           "parts": [{"type": "text", "text": open(sys.argv[1]).read()}]}, sys.stdout)
PY

CODE=$(curl -s -m 60 -o /tmp/send.out -w '%{http_code}' -X POST \
  "$BASE/session/$SID/prompt_async" -H 'Content-Type: application/json' -d @/tmp/body.json)
echo "prompt_async=$CODE session=$SID model=$MODEL" | tee "$OUT"
[ "$CODE" = "204" ] || { head -c 600 /tmp/send.out | tee -a "$OUT"; exit 1; }

# A healthy run creates the assistant message almost at once. If it never
# appears, the panel rejected the request (e.g. model tag unknown to it) and
# published session.error; without this check we would wait 40 minutes.
sleep ${STALL_WAIT:-15}
N=$(sqlite3 "$DB" "select count(*) from message where session_id='$SID' and json_extract(data,'\$.role')='assistant';" 2>/dev/null)
if [ "${N:-0}" = "0" ]; then
  echo "STALL: assistant message never started - panel did not accept model $MODEL" | tee -a "$OUT"
  exit 3
fi

for i in $(seq 1 240); do
  DONE=$(sqlite3 "$DB" "select json_extract(data,'\$.time.completed') from message where session_id='$SID' and json_extract(data,'\$.role')='assistant' order by time_created desc limit 1;" 2>/dev/null)
  if [ -n "$DONE" ] && [ "$DONE" != "null" ]; then echo "completed after $((i*10))s" | tee -a "$OUT"; break; fi
  sleep 10
done

{
  echo "=== TOOL CALLS ==="
  sqlite3 "$DB" "select json_extract(data,'\$.tool') || ' | ' || substr(coalesce(json_extract(data,'\$.state.input.command'), json_extract(data,'\$.state.input')),1,300) from part where session_id='$SID' and json_extract(data,'\$.type')='tool' order by time_created;" 2>/dev/null
  echo
  echo "=== ASSISTANT TEXT ==="
  sqlite3 "$DB" "select json_extract(data,'\$.text') from part where session_id='$SID' and json_extract(data,'\$.type')='text' order by time_created;" 2>/dev/null
  echo
  echo "=== REPORTS ==="
  sqlite3 "$DB" "select id || ' | ' || json_extract(data,'\$.state.status') || ' | ' || coalesce(json_extract(data,'\$.state.error'),'') from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability';" 2>/dev/null
} >> "$OUT" 2>&1
echo "LOG=$OUT"
