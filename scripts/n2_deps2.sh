#!/bin/bash
# Base stack for the CyberStrike stand (Ubuntu 24.04, no GPU).
set -u
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
exec >> /root/deps.log 2>&1
echo "=== START $(date -Is)"

PKGS="curl wget git jq sqlite3 unzip zip tar rsync ca-certificates gnupg lsb-release \
apt-transport-https software-properties-common build-essential pkg-config \
python3 python3-pip python3-venv python3-dev python3-full \
nginx openssl libpcap-dev libssl-dev libffi-dev zlib1g-dev \
htop tmux nano vim less net-tools lsof psmisc procps tree fuser \
fail2ban logrotate cron man-db"

echo "--- apt install base"
apt-get install -y --no-install-recommends $PKGS
echo "rc=$?"

echo "--- pip libs"
python3 -m pip install --break-system-packages --quiet --upgrade pip 2>&1 | tail -2
python3 -m pip install --break-system-packages --quiet requests websocket-client psutil 2>&1 | tail -3
echo "pip_rc=$?"

echo "--- node 20"
if ! command -v node >/dev/null 2>&1; then
  curl -fsSL https://deb.nodesource.com/setup_20.x -o /tmp/nodesetup.sh
  bash /tmp/nodesetup.sh
  apt-get install -y nodejs
fi
echo "node=$(node -v 2>/dev/null) npm=$(npm -v 2>/dev/null)"

echo "--- nginx"
systemctl enable --now nginx
systemctl is-active nginx

echo "--- versions"
python3 -V; git --version; nginx -v 2>&1; jq --version; sqlite3 --version | cut -d' ' -f1

echo "=== DONE $(date -Is)"
touch /root/deps.done
