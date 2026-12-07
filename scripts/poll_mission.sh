#!/bin/bash
# poll_mission.sh <session-id> — прогресс миссии
SID="${1:?usage: poll_mission.sh <session-id>}"
DB=/root/.local/share/cyberstrike/cyberstrike.db
echo "parts=$(sqlite3 "$DB" "select count(*) from part where session_id='$SID';")"
echo "--- tools ---"
sqlite3 "$DB" "select coalesce(json_extract(data,'\$.tool'), json_extract(data,'\$.type')) || ' x' || count(*) from part where session_id='$SID' group by coalesce(json_extract(data,'\$.tool'), json_extract(data,'\$.type')) order by count(*) desc;" | head -25
echo "--- last parts ---"
sqlite3 "$DB" "select substr(replace(coalesce(json_extract(data,'\$.state.input'), json_extract(data,'\$.text'), json_extract(data,'\$.state.output'), ''), char(10), ' '), 1, 170) from part where session_id='$SID' order by time_created desc limit 8;"
echo "--- done? ---"
sqlite3 "$DB" "select json_extract(data,'\$.time.completed') from message where session_id='$SID' and json_extract(data,'\$.role')='assistant' order by time_created desc limit 1;"
