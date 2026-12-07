#!/bin/bash
# Make the NVIDIA stack load at boot, then refresh device firmware metadata via fwupd.
set -u
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
exec >> /root/drivers-finalize.log 2>&1
echo "=== START $(date -Is)"

echo "--- ensure modules load at boot"
cat > /etc/modules-load.d/nvidia.conf <<'EOF'
nvidia
nvidia_modeset
nvidia_uvm
nvidia_drm
EOF
cat /etc/modules-load.d/nvidia.conf

echo "--- nouveau stays blacklisted"
cat /etc/modprobe.d/blacklist-nouveau.conf

echo "--- persistence daemon"
systemctl enable --now nvidia-persistenced 2>&1 | tail -2
systemctl is-active nvidia-persistenced 2>/dev/null || echo "persistenced not active"

echo "--- install firmware tooling"
apt-get install -y --no-install-recommends fwupd 2>&1 | tail -6
command -v fwupdmgr && fwupdmgr --version 2>/dev/null | head -3

echo "--- refresh metadata"
timeout 180 fwupdmgr refresh --force 2>&1 | tail -8

echo "--- devices seen by fwupd"
timeout 120 fwupdmgr get-devices 2>&1 | head -40

echo "--- available firmware updates"
timeout 120 fwupdmgr get-updates 2>&1 | tail -25

echo "=== DONE $(date -Is)"
touch /root/drivers-finalize.done
