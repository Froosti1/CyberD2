#!/bin/bash
exec ssh -i /home/user/n2.key -o BatchMode=yes -o StrictHostKeyChecking=no \
  -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15 -o ServerAliveInterval=15 \
  -o ServerAliveCountMax=4 root@194.247.183.45 "$@"
