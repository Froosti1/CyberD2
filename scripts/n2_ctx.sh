#!/bin/bash
set -eu
# --- ollama: global context + q8 KV cache
mkdir -p /etc/systemd/system/ollama.service.d
cat > /etc/systemd/system/ollama.service.d/context.conf <<'CONF'
[Service]
Environment=OLLAMA_CONTEXT_LENGTH=73728
Environment=OLLAMA_KV_CACHE_TYPE=q8_0
Environment=OLLAMA_FLASH_ATTENTION=1
CONF
# --- llama.cpp: bump ctx to 73728 for GLM-5.3
cp -n /etc/systemd/system/llama-glm53.service /root/llama-glm53.service.bak-$(date +%Y%m%d-%H%M%S)
sed -i 's/ -c 8192 / -c 73728 /' /etc/systemd/system/llama-glm53.service
grep -n 'ExecStart' /etc/systemd/system/llama-glm53.service
systemctl daemon-reload
systemctl restart ollama
sleep 3
systemctl is-active ollama
systemctl show ollama -p Environment | tr ' ' '\n' | grep -E 'OLLAMA_(CONTEXT|KV|FLASH)' || true
