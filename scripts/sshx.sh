#!/bin/bash
# SSH with connection-level retries; remote exit codes are passed through.
for i in $(seq 1 6); do
  out=$(ssh -i /home/user/n2.key -o BatchMode=yes -o StrictHostKeyChecking=no \
        -o UserKnownHostsFile=/dev/null -o ConnectTimeout=45 -o ServerAliveInterval=15 \
        root@194.247.183.45 "$@" 2>&1)
  rc=$?
  if [ "$rc" -ne 255 ]; then
    printf '%s\n' "$out"
    exit "$rc"
  fi
  echo "[sshx retry $i] $(printf '%s' "$out" | tail -1)" >&2
  sleep 20
done
echo "[sshx] connection failed after 6 attempts" >&2
exit 255
