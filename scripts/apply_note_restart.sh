#!/bin/bash
# Дожидается паузы между миссиями (run_one не запущен) и перезапускает шим,
# чтобы патч note-echo вступил в силу без потери текущей миссии.
set -u
LOG=/root/note_restart.log
echo "WAIT_GAP $(date -u)" >> "$LOG"

for i in $(seq 1 240); do
  if [ "$(ps -ef | grep -c '[r]un_one.sh')" -eq 0 ]; then
    echo "GAP_FOUND $(date -u)" >> "$LOG"
    python3 -m py_compile /opt/llm-shim/llm_shim.py 2>>"$LOG" || {
      echo "COMPILE_FAIL $(date -u)" >> "$LOG"; exit 1; }
    systemctl restart llm-shim-ollama >>"$LOG" 2>&1
    sleep 3
    echo "SHIM=$(systemctl is-active llm-shim-ollama) $(date -u)" >> "$LOG"
    sha256sum /opt/llm-shim/llm_shim.py >> "$LOG"
    exit 0
  fi
  sleep 5
done
echo "NO_GAP_TIMEOUT $(date -u)" >> "$LOG"
exit 1
