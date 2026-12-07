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
