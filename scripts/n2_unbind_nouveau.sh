#!/bin/bash
# Detach nouveau from the four RTX 4090s and bind the NVIDIA driver, without a reboot.
set -u
exec >> /root/unbind.log 2>&1
echo "=== UNBIND $(date -Is)"

DEVS="0000:43:00.0 0000:44:00.0 0000:c3:00.0 0000:c4:00.0"

echo "--- who holds /dev/fb0"
fuser -v /dev/fb0 2>&1 | head -3 || true

echo "--- refcount before"
lsmod | awk '$1=="nouveau"{print "nouveau refcount="$3}'

echo "--- unbind from PCI"
for d in $DEVS; do
  if [ -e "/sys/bus/pci/drivers/nouveau/$d" ]; then
    printf "%s " "$d"
    echo "$d" > /sys/bus/pci/drivers/nouveau/unbind 2>&1 && echo "unbound" || echo "unbind FAILED"
  else
    echo "$d not bound to nouveau"
  fi
done
sleep 2

echo "--- try removing nouveau"
modprobe -r nouveau 2>&1 | head -3
lsmod | grep -q "^nouveau" && echo "nouveau still loaded" || echo "nouveau removed"

echo "--- load nvidia"
for m in nvidia nvidia_modeset nvidia_uvm nvidia_drm; do
  printf "%-15s " "$m"
  modprobe "$m" 2>&1 | head -1 && echo "ok"
done
sleep 2
lsmod | grep -E "^nvidia" | awk '{print $1, "used="$3}'

echo "--- driver binding"
for d in $DEVS; do
  printf "%-14s -> " "$d"
  basename "$(readlink /sys/bus/pci/devices/$d/driver 2>/dev/null)" 2>/dev/null || echo "none"
done

echo "--- nvidia-smi"
nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv 2>&1 | head -6
echo "=== END $(date -Is)"
