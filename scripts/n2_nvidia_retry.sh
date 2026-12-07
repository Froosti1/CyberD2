#!/bin/bash
# Finish the NVIDIA driver install: fast mirror, resume the cached debs, proper exit code.
set -u
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
exec >> /root/nvidia-retry.log 2>&1
echo "=== RETRY START $(date -Is)"

MIRROR="http://archive.ubuntu.com/ubuntu"
cp -f /etc/apt/sources.list.d/ubuntu.sources /root/backup/ubuntu.sources.pre-retry 2>/dev/null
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

echo "--- apt update"
apt-get update -y -o Acquire::Retries=5 2>&1 | tail -6

echo "--- download only (resumable, retries)"
apt-get install -y --fix-missing --download-only \
  -o Acquire::Retries=8 -o Acquire::http::Timeout=60 -o Acquire::https::Timeout=60 \
  nvidia-driver-595-open 2>&1 | tail -8
dl_rc=$?
echo "download_rc=$dl_rc"

echo "--- cache size"
du -sh /var/cache/apt/archives 2>/dev/null

echo "--- install from cache"
apt-get install -y --fix-missing \
  -o Acquire::Retries=8 -o Acquire::http::Timeout=60 \
  nvidia-driver-595-open 2>&1 | tail -25
inst_rc=$?
echo "install_rc=$inst_rc"

echo "--- packages"
dpkg -l | grep -E "^ii  (nvidia|libnvidia)" | awk '{print $2, $3}' | head -15
echo "--- binary"
ls -l /usr/bin/nvidia-smi 2>/dev/null || echo "nvidia-smi missing"
echo "--- dkms"
dkms status 2>/dev/null || echo "dkms empty"
echo "--- module"
modinfo nvidia 2>/dev/null | grep -E "^(filename|version)" | head -2 || echo "no module"

echo "=== RETRY DONE $(date -Is) download_rc=$dl_rc install_rc=$inst_rc"
touch /root/nvidia-retry.done
