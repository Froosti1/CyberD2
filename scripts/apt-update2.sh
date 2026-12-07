#!/bin/bash
set -u
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
export APT_LISTCHANGES_FRONTEND=none
exec >> /root/apt-update2.log 2>&1
echo "=== START $(date -Is)"
echo "--- update"
apt-get update -y
echo "--- simul"
apt-get -s upgrade | grep -E "^[0-9]+ upgraded" || echo none
echo "--- full-upgrade"
apt-get full-upgrade -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold
echo "--- autoremove"
apt-get autoremove -y
echo "--- after"
apt-get -s upgrade | grep -E "^[0-9]+ upgraded" || echo none
echo "--- reboot required"
[ -f /var/run/reboot-required ] && cat /var/run/reboot-required || echo no
echo "=== DONE $(date -Is)"
