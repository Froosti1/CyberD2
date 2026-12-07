#!/bin/bash
# Push the cloud-side helper scripts and mission prompts to the VPS over the persistent connection.
set -u
SOCK=/tmp/vps-cm.sock
SCP=(scp -o ControlPath=$SOCK -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR)

FILES=(
  /home/user/patch_inplace.py
  /home/user/patch_inplace2.py
  /home/user/patch_web.py
  /home/user/psh2.py
  /home/user/push_run.py
  /home/user/hcmd_20261117.py
  /home/user/mon_20261117.py
  /home/user/steer_send_20261117.py
  /home/user/mission_launch_20261117.py
  /home/user/cleanup_sessions_20261117.py
  /home/user/cleanup_shell_sessions_20261117.py
  /home/user/spawn_check_20261117.py
  /home/user/verify_price_xss_20261117.py
  /home/user/mission_wondertech_20261117.txt
  /home/user/mission_wondertech_v2_20261117.txt
  /home/user/steer_wondertech_20261117.txt
)

for f in "${FILES[@]}"; do
  [ -f "$f" ] || { echo "skip (absent) $f"; continue; }
  out=$("${SCP[@]}" "$f" root@158.255.3.242:/root/ 2>&1)
  [ -z "$out" ] && echo "ok  $(basename "$f")" || echo "ERR $f: $out"
done
