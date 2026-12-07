#!/bin/bash
# Run patch_inplace.py on the server over one SSH connection, retrying until sshd answers.
SSH=(ssh -i /home/user/id_ed25519 -o BatchMode=yes -o ConnectTimeout=20
     -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
     root@158.255.3.242)

for i in $(seq 1 20); do
  if "${SSH[@]}" 'true' 2>/dev/null; then
    echo "=== ssh ok on attempt $i ==="
    "${SSH[@]}" 'python3 -' < /home/user/patch_inplace.py
    echo "=== exit=$? ==="
    "${SSH[@]}" 'grep -o "assets/index-[^\"]*\.js" /opt/cyberstrike/web/index.html; grep -c "I()?.review?.mode?.()" /opt/cyberstrike/web/assets/index-x50gLlH2.js; ls /opt/cyberstrike/web/assets/ | grep -c p1'
    exit 0
  fi
  echo "attempt $i blocked"
  sleep 12
done
echo SSH_DEAD
exit 1
