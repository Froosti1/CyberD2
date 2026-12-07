#!/bin/bash
# Wait for SSH to become usable, then run the bundle patch on the VPS.
SSH=(ssh -i /home/user/id_ed25519 -o BatchMode=yes -o ConnectTimeout=20
     -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
     root@158.255.3.242)

for i in $(seq 1 20); do
  out=$("${SSH[@]}" 'echo REMOTE_OK; uptime' 2>&1)
  if echo "$out" | grep -q REMOTE_OK; then
    echo "=== SSH up on attempt $i ==="
    echo "$out"
    echo "=== running patch ==="
    "${SSH[@]}" 'python3 /root/patch_bundle.py' 2>&1
    echo "=== verify ==="
    "${SSH[@]}" 'grep -o "assets/index-[^\"]*\.js" /usr/lib/node_modules/@cyberstrike-io/cyberstrike/web/index.html; ls -la /usr/lib/node_modules/@cyberstrike-io/cyberstrike/web/assets/ | grep p1' 2>&1
    exit 0
  fi
  echo "attempt $i: $(echo "$out" | head -1)"
  sleep 15
done
echo "SSH_NEVER_CAME_UP"
exit 1
