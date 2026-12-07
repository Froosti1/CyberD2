#!/bin/bash
# One-shot mission runner: a SINGLE user message, then analysis.
# This is the round-5 target: finish evidence -> register -> report without a
# second nudge from the operator.
#   run_one.sh <model> <prompt-file> <tag> [timeout]
set -u
MODEL="${1:?model}"
PROMPT_FILE="${2:?prompt}"
TAG="${3:?tag}"
TO="${4:-420}"
# Уровень стенда: 5-й аргумент, иначе по имени промпта, иначе high.
LEVEL="${5:-}"
if [ -z "$LEVEL" ]; then
  case "$PROMPT_FILE" in
    *med*) LEVEL=medium ;;
    *low*) LEVEL=low ;;
    *) LEVEL=high ;;
  esac
fi
LOG="/root/one_${TAG}.log"
DONE="/root/one_${TAG}.done"
DB=/root/.local/share/cyberstrike/cyberstrike.db

rm -f "$DONE"
trap 'rm -f /tmp/cs_evid_mission' EXIT
{
  echo "MODEL=$MODEL TAG=$TAG START=$(date +%H:%M:%S)"
  SID=$(python3 /root/new_session.py 4096 "one$TAG" | tr -dc 'A-Za-z0-9_\n' | tail -1)
  echo "SID=$SID"
  echo "$SID" >/root/current_sid.txt
  echo "$SID" >/root/evid_session
  echo "$SID" >/tmp/cs_evid_session
touch /tmp/cs_evid_mission
  echo "$LEVEL" >/tmp/cs_evid_level
  echo "$LEVEL" >/root/level_allow.txt
  echo "LEVEL=$LEVEL"
  cp -f /root/scope_allow.txt /tmp/cs_evid_scope 2>/dev/null || true
  sed "s/__SID__/$SID/g" "$PROMPT_FILE" >"/tmp/m-one-$TAG.txt"
  SCOPE_SRC="${PROMPT_FILE%.*}.scope"
  if [ -f "$SCOPE_SRC" ]; then
    cp "$SCOPE_SRC" /root/scope_allow.txt
    echo "SCOPE=$(tr '\n' ' ' < /root/scope_allow.txt)"
  else
    rm -f /root/scope_allow.txt
    echo "SCOPE=none (gate inactive)"
  fi
  timeout "$TO" bash /root/mission_run.sh "$SID" "$MODEL" "/tmp/m-one-$TAG.txt" ollama-local 2>&1 | tail -40
  echo "--- calls by message ---"
  sqlite3 "$DB" "select message_id, count(*), group_concat(json_extract(data,'\$.tool'),'+') \
    from part where session_id='$SID' and json_extract(data,'\$.type')='tool' \
    group by message_id order by min(time_created);"
  echo "--- totals ---"
  sqlite3 "$DB" "select json_extract(data,'\$.tool')||' x'||count(*) from part \
    where session_id='$SID' and json_extract(data,'\$.type')='tool' group by 1 order by 2 desc;"
  echo "--- findings ---"
  sqlite3 "$DB" "select count(*)||' finding(s)' from vulnerability where session_id='$SID';"
  echo "--- report errors ---"
  sqlite3 "$DB" "select substr(coalesce(json_extract(data,'\$.state.error'),'ok'),1,60) \
    from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability';"
  echo "EXIT=0 END=$(date +%H:%M:%S)"
} >"$LOG" 2>&1
rm -f /root/evid_session /tmp/cs_evid_session /tmp/cs_evid_scope
rm -f /tmp/cs_evid_level
touch "$DONE"
