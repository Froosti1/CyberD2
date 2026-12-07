#!/bin/bash
# Start the package update fully detached so it survives the SSH session.
set -u
rm -f /root/apt-update.log /root/apt-update.done
cat > /root/apt-update.sh <<'EOS'
#!/bin/bash
set -u
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
export APT_LISTCHANGES_FRONTEND=none
{
  echo "=== START $(date -Is)"
  echo "--- update"
  apt-get update -y -o Acquire::Retries=5 2>&1 | tail -6
  echo "--- simul before"
  apt-get -s upgrade 2>/dev/null | grep -E "^[0-9]+ upgraded" || echo none
  echo "--- full-upgrade"
  apt-get full-upgrade -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold -o Acquire::Retries=5 2>&1 | tail -15
  echo "--- autoremove"
  apt-get autoremove -y 2>&1 | tail -3
  echo "--- simul after"
  apt-get -s upgrade 2>/dev/null | grep -E "^[0-9]+ upgraded" || echo none
  echo "--- reboot required"
  if [ -f /var/run/reboot-required ]; then cat /var/run/reboot-required; else echo no; fi
  echo "=== DONE $(date -Is)"
} > /root/apt-update.log 2>&1
touch /root/apt-update.done
EOS
chmod +x /root/apt-update.sh
setsid nohup /root/apt-update.sh < /dev/null > /dev/null 2>&1 &
sleep 8
echo "--- PID/PROCS"
pgrep -af "apt-get|apt-update" | head -4
echo "--- LOG"
cat /root/apt-update.log 2>/dev/null | tail -6
