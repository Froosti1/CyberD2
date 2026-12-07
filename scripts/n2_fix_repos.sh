#!/bin/bash
# Switch Ubuntu sources to a fast mirror and install the base packages.
set -u
export DEBIAN_FRONTEND=noninteractive
exec >> /root/repos.log 2>&1
echo "=== START $(date -Is)"

MIRROR="https://mirrors.edge.kernel.org/ubuntu"

echo "--- current sources"
ls /etc/apt/sources.list.d/ 2>/dev/null
cat /etc/apt/sources.list.d/ubuntu.sources 2>/dev/null | head -20

echo "--- backup + rewrite"
mkdir -p /root/backup
cp -f /etc/apt/sources.list.d/ubuntu.sources /root/backup/ubuntu.sources.$(date +%s) 2>/dev/null
cat > /etc/apt/sources.list.d/ubuntu.sources <<EOF
Types: deb
URIs: $MIRROR
Suites: noble noble-updates noble-backports
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: $MIRROR
Suites: noble-security
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
EOF
[ -f /etc/apt/sources.list ] && cp -f /etc/apt/sources.list /root/backup/sources.list.$(date +%s) && : > /etc/apt/sources.list
cat /etc/apt/sources.list.d/ubuntu.sources

echo "--- update"
apt-get update -y 2>&1 | tail -8

echo "--- install"
apt-get install -y --no-install-recommends \
  git jq sqlite3 nginx apache2-utils rsync unzip zip wget tree \
  python3-pip python3-venv pkg-config 2>&1 | tail -12

echo "--- verify"
for t in git jq sqlite3 nginx htpasswd rsync unzip; do
  printf "%-10s " "$t"; command -v $t || echo MISSING
done
git --version 2>/dev/null; nginx -v 2>&1; jq --version 2>/dev/null

echo "=== DONE $(date -Is)"
touch /root/repos.done
