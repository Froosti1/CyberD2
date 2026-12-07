#!/bin/bash
# Retry pushing the 2026-11-17 backup to B1tBit/CyberStrike-fork until the deploy key is allowed.
REPO=/root/cs-backup-20261117
LOG=/root/cs-backup-push.log
CNT=/root/.cs-backup-attempts
BR=backup/2026-11-17
MAX=720

cd "$REPO" || { echo "$(date -Is) no repo" >> "$LOG"; exit 1; }
n=$(cat "$CNT" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "$CNT"

if [ "$n" -gt "$MAX" ]; then
  echo "$(date -Is) STOP attempt cap $MAX reached" >> "$LOG"
  systemctl disable --now cs-backup-push.timer 2>/dev/null
  exit 0
fi

out=$(GIT_SSH_COMMAND="ssh -i /root/.ssh/deploy_repo_aiedit -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=20" \
      timeout 150 git push origin "HEAD:refs/heads/$BR" 2>&1)
rc=$?

if [ $rc -eq 0 ]; then
  echo "$(date -Is) OK attempt=$n $out" >> "$LOG"
  git branch --set-upstream-to="origin/$BR" >/dev/null 2>&1
  systemctl disable --now cs-backup-push.timer 2>/dev/null
else
  echo "$(date -Is) FAIL attempt=$n $(echo "$out" | tr '\n' ' ' | cut -c1-240)" >> "$LOG"
fi
exit 0
