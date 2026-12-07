#!/bin/bash
# Launch one end-to-end mission against the installed release artifact.
LOG=${1:-/root/e2e_lab14.log}
TARGET=${2:-http://172.17.0.1:8083/}
STEPS=${3:-16}
cd /root || exit 1
pkill -f 'e2e_driver[.]py' 2>/dev/null
sleep 1
rm -f "$LOG"
docker exec -w / -u 0 aipaf-lab sh /tmp/lab_reset.sh >/dev/null 2>&1
setsid nohup env AIPAF_CONFIG=/root/.local/share/aipaf/config/aipaf.yaml \
  AIPAF_AUTO_APPROVE=1 \
  /root/aipaf-rel/venv/bin/python /root/e2e_driver.py "$TARGET" "$STEPS" \
  >"$LOG" 2>&1 </dev/null &
sleep 6
echo "launched pid=$(pgrep -f 'e2e_driver[.]py' | head -1)"
head -3 "$LOG"
