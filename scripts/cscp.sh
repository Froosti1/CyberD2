#!/bin/bash
exec scp -i /home/user/n2.key -o BatchMode=yes -o StrictHostKeyChecking=no \
  -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15 "$@"
