#!/bin/bash
# Switch from nouveau to the NVIDIA driver, ideally without a reboot.
set -u
exec >> /root/gpu-activate.log 2>&1
echo "=== ACTIVATE $(date -Is)"

echo "--- current state"
lsmod | grep -E "^nouveau|^nvidia" || echo "no gpu modules loaded"

echo "--- try unloading nouveau"
if lsmod | grep -q "^nouveau"; then
  # console may hold the device; stop getty on the framebuffer is unnecessary on headless
  modprobe -r nouveau 2>&1 | tail -3
  sleep 2
  lsmod | grep -q "^nouveau" && echo "nouveau STILL loaded" || echo "nouveau unloaded"
fi

echo "--- load nvidia stack"
modprobe nvidia 2>&1 | tail -3
modprobe nvidia_uvm 2>&1 | tail -2
modprobe nvidia_modeset 2>&1 | tail -2
modprobe nvidia_drm 2>&1 | tail -2
sleep 2
lsmod | grep -E "^nvidia" || echo "nvidia modules NOT loaded"

echo "--- device nodes"
nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv 2>&1 | head -8
echo "--- full smi head"
nvidia-smi 2>&1 | head -14
