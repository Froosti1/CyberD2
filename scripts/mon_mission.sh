#!/bin/bash
# mon_mission.sh <session_id> — короткий снимок хода миссии.
set -u
SID="${1:?usage: mon_mission.sh <session_id>}"
DB=/root/.local/share/cyberstrike/cyberstrike.db
date -u
echo "run_one=$(ps -ef | grep -c '[r]un_one.sh')"
echo "--- tool calls ---"
sqlite3 "$DB" "select json_extract(data,'\$.tool') || ' | ' || substr(coalesce(json_extract(data,'\$.state.input.command'), json_extract(data,'\$.state.input.description'), json_extract(data,'\$.state.input.title'), ''),1,120) from part where session_id='$SID' and json_extract(data,'\$.type')='tool' order by time_created;" 2>/dev/null
echo "--- findings ---"
sqlite3 "$DB" "select count(*) from vulnerability where session_id='$SID';" 2>/dev/null
echo "--- policy for session (last 8) ---"
grep -F "$SID" /var/log/llm-tools.log 2>/dev/null | grep -oE "POLICY [a-z_]+ .*" | tail -8
