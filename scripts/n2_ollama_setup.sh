#!/bin/bash
# Install a proper ollama.service (the installer left only the binary) and start it on 4 GPUs.
set -u
exec >> /root/ollama-setup.log 2>&1
echo "=== START $(date -Is)"

id ollama >/dev/null 2>&1 || useradd -r -s /bin/false -d /usr/share/ollama ollama
mkdir -p /usr/share/ollama/.ollama/models
chown -R ollama:ollama /usr/share/ollama

cat > /etc/systemd/system/ollama.service <<'EOF'
[Unit]
Description=Ollama local LLM server
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=ollama
Group=ollama
ExecStart=/usr/local/bin/ollama serve
Restart=always
RestartSec=3
Environment="HOME=/usr/share/ollama"
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_MODELS=/usr/share/ollama/.ollama/models"
Environment="OLLAMA_KEEP_ALIVE=30m"
Environment="OLLAMA_NUM_PARALLEL=2"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
Environment="CUDA_VISIBLE_DEVICES=0,1,2,3"
Environment="OLLAMA_SCHED_SPREAD=1"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_DEBUG=0"

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now ollama
sleep 6
echo "--- state"
systemctl is-active ollama
curl -s -m 8 http://127.0.0.1:11434/api/version; echo
echo "--- gpu visibility from the service"
journalctl -u ollama -n 25 --no-pager 2>&1 | grep -i -E "cuda|gpu|inference|memory" | tail -12

echo "=== DONE $(date -Is)"
