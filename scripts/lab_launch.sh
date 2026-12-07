#!/bin/bash
# Launch one end-to-end lab mission in the background.
LOG=${1:-/root/e2e_lab12.log}
TARGET=${2:-http://172.17.0.1:8083/}
STEPS=${3:-16}
cd /root || exit 1
pkill -f e2e_driver.py 2>/dev/null
sleep 1
rm -f "$LOG"
setsid nohup env PYTHONPATH=/root/AIPAF-main \
  AIPAF_CONFIG=/root/.local/share/aipaf/config/aipaf.yaml \
  AIPAF_AUTO_APPROVE=1 \
  /root/.local/share/aipaf/current/venv/bin/python /root/e2e_driver.py "$TARGET" "$STEPS" \
  >"$LOG" 2>&1 </dev/null &
sleep 5
echo "launched pid=$(pgrep -f e2e_driver.py | head -1)"
head -3 "$LOG"
