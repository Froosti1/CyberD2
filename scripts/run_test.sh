#!/bin/bash
# run_test.sh <model> <mission-file> [timeout] — run a mission and summarise tools/report
set -uo pipefail
M="${1:?model}"
F="${2:?mission file}"
T="${3:-380}"
DB=/root/.local/share/cyberstrike/cyberstrike.db

SID=$(python3 /root/new_session.py 4096 "t$(date +%H%M%S)")
echo "SID=$SID"
sed "s/__SID__/$SID/g" "$F" > /tmp/mission_test.txt

timeout "$T" bash /root/mission_run.sh "$SID" "$M" /tmp/mission_test.txt

echo "--- tools ---"
sqlite3 "$DB" "select json_extract(data,'\$.tool')||' | '||substr(coalesce(json_extract(data,'\$.state.input.command'), json_extract(data,'\$.state.input.title'),''),1,110) from part where session_id='$SID' and json_extract(data,'\$.type')='tool' order by time_created limit 10;"

echo "--- report attempts ---"
sqlite3 "$DB" "select count(*) from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability';"

echo "--- last report result ---"
sqlite3 "$DB" "select substr(coalesce(json_extract(data,'\$.state.error'), json_extract(data,'\$.state.output'),''),1,420) from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability' order by time_created desc limit 1;"

echo "--- step finish ---"
sqlite3 "$DB" "select coalesce(json_extract(data,'\$.tokens.input'),0)||'/'||coalesce(json_extract(data,'\$.tokens.output'),0) from part where session_id='$SID' and json_extract(data,'\$.type')='step-finish';" | tail -6
