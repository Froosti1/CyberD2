#!/bin/bash
# run_test2.sh <model> <promptA> <promptB> [timeoutA] [timeoutB]
# Two prompts in ONE session: evidence first, registration second.
set -uo pipefail
M="${1:?model}"; A="${2:?promptA}"; B="${3:?promptB}"
TA="${4:-150}"; TB="${5:-300}"
DB=/root/.local/share/cyberstrike/cyberstrike.db

SID=$(python3 /root/new_session.py 4096 "t$(date +%H%M%S)")
echo "SID=$SID"
echo "$SID" > /root/current_sid.txt

timeout "$TA" bash /root/mission_run.sh "$SID" "$M" "$A" >/dev/null 2>&1
echo "--- after A ---"
sqlite3 "$DB" "select json_extract(data,'\$.tool') from part where session_id='$SID' and json_extract(data,'\$.type')='tool' order by time_created;"

timeout "$TB" bash /root/mission_run.sh "$SID" "$M" "$B" >/dev/null 2>&1
echo "--- after B ---"
sqlite3 "$DB" "select json_extract(data,'\$.tool')||' | '||substr(coalesce(json_extract(data,'\$.state.input.title'), json_extract(data,'\$.state.input.command'),''),1,90) from part where session_id='$SID' and json_extract(data,'\$.type')='tool' order by time_created limit 12;"

echo "--- report result ---"
sqlite3 "$DB" "select substr(coalesce(json_extract(data,'\$.state.error'), json_extract(data,'\$.state.output'),''),1,400) from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability' order by time_created desc limit 1;"

echo "--- ids ingested ---"
sqlite3 "$DB" "select id from request where session_id='$SID' order by time_created desc limit 3;"
