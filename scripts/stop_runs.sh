#!/bin/bash
# Останавливает оставшиеся прогоны серий и гасит сессии панели.
pkill -f 'series_medium[0-9]' 2>/dev/null
pkill -f 'bash /root/run_one' 2>/dev/null
pkill -f 'timeout 1300 bash' 2>/dev/null
sleep 2
python3 /root/abort_stale.py 2>&1 | tail -2
echo "RUNNERS=$(pgrep -fc 'run_one.sh' || true)"
echo "SERIES=$(pgrep -fc 'series_medium[0-9]' || true)"
systemctl is-active llm-shim-ollama.service
