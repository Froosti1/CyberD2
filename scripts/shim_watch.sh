#!/bin/bash
# Watches /var/log/llm-tools.log for anomalies since the last run.
# Never fails the unit: it reports through syslog and a status file.
set -u
LOG=${WATCH_LOG:-/var/log/llm-tools.log}
DIR=${WATCH_DIR:-/var/lib/shim-watch}
STATE=$DIR/offset
mkdir -p "$DIR"

[ -f "$LOG" ] || exit 0
size=$(stat -c %s "$LOG")
prev=$(cat "$STATE" 2>/dev/null || echo 0)
case "$prev" in ''|*[!0-9]*) prev=0 ;; esac
if [ "$size" -lt "$prev" ]; then prev=0; fi        # log rotated
if [ "$size" -eq "$prev" ]; then exit 0; fi

new=$(tail -c +$((prev + 1)) "$LOG" | head -c 3000000)
hook=$(printf '%s' "$new" | grep -c "HOOK_ERR")
hard=$(printf '%s' "$new" | grep -c "HARD_STOP_DROP")
block=$(printf '%s' "$new" | grep -c "blocked_tool")

echo "$size" > "$STATE"
printf '{"ts":"%s","hook_err":%d,"hard_stop":%d,"blocked_tool":%d,"bytes":%d}\n' \
  "$(date -Is)" "$hook" "$hard" "$block" "$((size - prev))" > "$DIR/last.json"

if [ "$hook" -gt 0 ] || [ "$hard" -gt 0 ]; then
  logger -t shim-watch "HOOK_ERR=$hook HARD_STOP_DROP=$hard blocked_tool=$block"
fi
exit 0
