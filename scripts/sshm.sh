#!/bin/bash
# One persistent SSH connection for the whole session.
# Reusing a control socket avoids the per-command handshake that this host
# answers with "Connection reset by peer" when commands come too close together.
set -u
HOST=root@194.247.183.45
KEY=/home/user/n2.key
SOCK=/tmp/ssh-cm-61113.sock
OPTS="-i $KEY -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=45 -o ServerAliveInterval=30 -o ServerAliveCountMax=6"

if ! ssh -S "$SOCK" -O check "$HOST" $OPTS >/dev/null 2>&1; then
  ssh -M -S "$SOCK" -fN "$HOST" $OPTS || { echo "master failed"; exit 255; }
  for i in $(seq 1 10); do
    ssh -S "$SOCK" -O check "$HOST" $OPTS >/dev/null 2>&1 && break
    sleep 1
  done
fi

exec ssh -S "$SOCK" "$HOST" $OPTS "$@"
