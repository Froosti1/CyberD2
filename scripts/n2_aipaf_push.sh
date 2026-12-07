#!/bin/bash
# Push the 194.247.183.45 snapshot to B1tBit/AIPAF as soon as the deploy key is accepted.
# Runs from a timer: keeps retrying, stops itself after a successful push or the attempt cap.
set -u
REPO=/root/aipaf-sync
BR=server-snapshot/2026-11-19
LOG=/root/aipaf-push.log
CNT=/root/.aipaf-attempts
MAX=${MAX:-720}

cd "$REPO" || { echo "$(date -Is) no repo" >> "$LOG"; exit 1; }
n=$(( $(cat "$CNT" 2>/dev/null || echo 0) + 1 ))
echo "$n" > "$CNT"

if [ "$n" -gt "$MAX" ]; then
  echo "$(date -Is) STOP attempt cap $MAX" >> "$LOG"
  systemctl disable --now aipaf-push.timer 2>/dev/null
  exit 0
fi

out=$(GIT_SSH_COMMAND="ssh -i /root/.ssh/aipaf_deploy -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=25" \
      timeout 300 git push origin "HEAD:refs/heads/$BR" 2>&1)
rc=$?

if [ $rc -eq 0 ]; then
  echo "$(date -Is) OK attempt=$n $(echo "$out" | tr '\n' ' ' | cut -c1-200)" >> "$LOG"
  git branch --set-upstream-to="origin/$BR" >/dev/null 2>&1
  systemctl disable --now aipaf-push.timer 2>/dev/null
else
  echo "$(date -Is) FAIL attempt=$n $(echo "$out" | tr '\n' ' ' | cut -c1-200)" >> "$LOG"
fi
exit 0
