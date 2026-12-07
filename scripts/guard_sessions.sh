#!/bin/bash
# Сторож сессий: во время миссии гасит все сессии панели, кроме текущей.
#
# Зачем. prompt_async живёт в панели дольше раннера: после таймаута
# run_one.sh старая сессия продолжает вызывать bash, а обёртка улик пишет
# её запросы под текущим /tmp/cs_evid_session. В результате чужие улики
# (и находки шима по ним) попадают в замеряемую миссию: t72 → lab_easy
# дал 7 записей DVWA, а серия medium шла на фоне пяти живых сессий.
#
#   guard_sessions.sh [interval_seconds]
set -u
INTERVAL="${1:-45}"
DB=/root/.local/share/cyberstrike/cyberstrike.db
while [ -f /tmp/cs_evid_mission ]; do
  CUR=$(cat /root/current_sid.txt 2>/dev/null)
  if [ -n "$CUR" ]; then
    for SID in $(sqlite3 "$DB" "select id from session order by time_created desc limit 20;"); do
      [ "$SID" = "$CUR" ] && continue
      OPEN=$(sqlite3 "$DB" "select count(*) from message where session_id='$SID' and json_extract(data,'\$.role')='assistant' and json_extract(data,'\$.time.completed') is null;")
      if [ "${OPEN:-0}" -gt 0 ]; then
        curl -s -m 5 -o /dev/null -X POST "http://127.0.0.1:4096/session/$SID/abort" || true
      fi
    done
  fi
  sleep "$INTERVAL"
done
