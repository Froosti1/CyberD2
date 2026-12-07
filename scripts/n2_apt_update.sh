#!/bin/bash
# Non-interactive full package update, safe against config prompts and needrestart.
set -u
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
export APT_LISTCHANGES_FRONTEND=none

echo "=== START $(date -Is)"
echo "--- apt-get update"
apt-get update -y -o Acquire::Retries=5 2>&1 | tail -5
echo "--- upgradable before"
apt-get -s upgrade 2>/dev/null | grep -E "^[0-9]+ upgraded" || echo "none"
echo "--- full-upgrade"
apt-get full-upgrade -y \
  -o Dpkg::Options::="--force-confdef" \
  -o Dpkg::Options::="--force-confold" \
  -o Acquire::Retries=5 2>&1 | tail -12
echo "--- autoremove"
apt-get autoremove -y 2>&1 | tail -3
echo "--- upgradable after"
apt-get -s upgrade 2>/dev/null | grep -E "^[0-9]+ upgraded" || echo "none"
echo "--- reboot required"
if [ -f /var/run/reboot-required ]; then cat /var/run/reboot-required; else echo "no"; fi
echo "=== DONE $(date -Is)"
