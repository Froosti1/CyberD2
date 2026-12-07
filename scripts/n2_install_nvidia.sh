#!/bin/bash
# Install the proprietary NVIDIA driver for 4x RTX 4090, blacklist nouveau, prepare for reload.
set -u
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
exec >> /root/nvidia-install.log 2>&1
echo "=== START $(date -Is)"

DRV="${DRV:-nvidia-driver-595-open}"
echo "--- target driver: $DRV"

echo "--- blacklist nouveau"
cat > /etc/modprobe.d/blacklist-nouveau.conf <<'EOF'
blacklist nouveau
options nouveau modeset=0
EOF
update-initramfs -u 2>&1 | tail -3

echo "--- apt install (this pulls several hundred MB)"
apt-get install -y "$DRV" 2>&1 | tail -25
rc=$?
echo "apt_rc=$rc"

echo "--- installed packages"
dpkg -l | grep -E "^ii  (nvidia|libnvidia)" | awk '{print $2, $3}' | head -20

echo "--- nvidia-smi binary"
ls -l /usr/bin/nvidia-smi 2>/dev/null || echo "nvidia-smi missing"

echo "--- module info"
modinfo nvidia 2>/dev/null | head -5 || echo "no nvidia module built"

echo "=== DONE $(date -Is) rc=$rc"
touch /root/nvidia-install.done
