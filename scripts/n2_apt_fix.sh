#!/bin/bash
# Restart the package update with IPv4 forced and unbuffered logging.
set -u

echo "--- stop the hung updater"
pkill -f "apt-update.sh" 2>/dev/null
pkill -f "apt-get update" 2>/dev/null
sleep 2
rm -f /var/lib/apt/lists/lock /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock 2>/dev/null
dpkg --configure -a 2>&1 | tail -3

echo "--- force IPv4 + retries"
cat > /etc/apt/apt.conf.d/99force-ipv4 <<'EOF'
Acquire::ForceIPv4 "true";
Acquire::Retries "5";
Acquire::http::Timeout "30";
Acquire::https::Timeout "30";
EOF
cat /etc/apt/apt.conf.d/99force-ipv4

echo "--- lists before"
du -sh /var/lib/apt/lists 2>/dev/null

cat > /root/apt-update2.sh <<'EOS'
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
EOS
chmod +x /root/apt-update2.sh
rm -f /root/apt-update2.log /root/apt-update.done
setsid nohup /root/apt-update2.sh < /dev/null > /dev/null 2>&1 &
sleep 25
echo "--- LOG (first 25s)"
tail -20 /root/apt-update2.log 2>/dev/null
echo "--- PROCS"
pgrep -af "apt-get" | head -3
