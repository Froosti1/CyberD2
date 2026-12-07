#!/bin/bash
# Base dependencies for the CyberStrike stand on Ubuntu 24.04.
set -u
export DEBIAN_FRONTEND=noninteractive

PKGS="curl wget git jq sqlite3 unzip zip tar rsync ca-certificates gnupg lsb-release \
apt-transport-https software-properties-common build-essential pkg-config \
python3 python3-pip python3-venv python3-dev python3-full \
nginx openssl libpcap-dev libssl-dev libffi-dev zlib1g-dev \
htop tmux nano vim less net-tools lsof psmisc procps tree \
fail2ban ufw logrotate cron man-db"

echo "=== apt install base $(date -Is)"
apt-get install -y --no-install-recommends $PKGS 2>&1 | tail -8
echo "=== pip: venv + libs"
python3 -m pip install --break-system-packages --quiet --upgrade pip 2>&1 | tail -2
python3 -m pip install --break-system-packages --quiet requests urllib3 websocket-client psutil 2>&1 | tail -3
echo "=== node 20"
if ! command -v node >/dev/null 2>&1 || [ "$(node -v 2>/dev/null | cut -c2-3)" -lt 20 ]; then
  curl -fsSL https://deb.nodesource.com/setup_20.x -o /tmp/nodesetup.sh
  bash /tmp/nodesetup.sh 2>&1 | tail -4
  apt-get install -y nodejs 2>&1 | tail -4
fi
echo "=== versions"
node -v; npm -v; python3 -V; git --version; nginx -v 2>&1
echo "=== ollama"
if ! command -v ollama >/dev/null 2>&1; then
  curl -fsSL https://ollama.com/install.sh -o /tmp/ollama.sh
  sh /tmp/ollama.sh 2>&1 | tail -8
fi
command -v ollama && ollama --version
echo "=== services"
systemctl enable --now nginx 2>&1 | tail -2
systemctl is-active nginx
echo "=== DONE $(date -Is)"
