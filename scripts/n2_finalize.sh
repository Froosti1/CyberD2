#!/bin/bash
# Python deps for the helper scripts, firewall, and MCP config placeholders.
set -u
export DEBIAN_FRONTEND=noninteractive
exec >> /root/finalize.log 2>&1
echo "=== FINALIZE $(date -Is)"

echo "--- python packages"
python3 -m pip install --break-system-packages --quiet requests websocket-client psutil 2>&1 | tail -3
python3 -c "import requests, websocket, psutil; print('py deps ok', requests.__version__)"

echo "--- firewall"
if command -v ufw >/dev/null 2>&1; then
  ufw allow 22/tcp >/dev/null 2>&1
  ufw allow 8773/tcp >/dev/null 2>&1
  ufw --force enable >/dev/null 2>&1
  ufw status | head -8
else
  echo "ufw not installed"
fi

echo "--- fail2ban"
systemctl enable --now fail2ban >/dev/null 2>&1
systemctl is-active fail2ban

echo "--- mcp config (servers disabled until Acunetix / models exist)"
mkdir -p /root/.config/cyberstrike
python3 - <<'PY'
import json
import os

path = "/root/.config/cyberstrike/cyberstrike.jsonc"
cfg = {
    "$schema": "https://cyberstrike.io/config.json",
    "provider": {},
    "permission": {
        "external_directory": "allow",
        "doom_loop": "deny",
        "edit": "allow",
        "bash": "allow",
        "webfetch": "allow",
    },
    "mcp": {
        "acunetix": {
            "type": "local",
            "command": ["python3", "/opt/axmcp/server.py"],
            "enabled": False,
            "timeout": 120000,
        },
        "localllm": {
            "type": "local",
            "command": ["python3", "/opt/localmcp/server.py"],
            "enabled": False,
            "timeout": 300000,
        },
    },
}
with open(path, "w", encoding="utf-8") as fh:
    json.dump(cfg, fh, indent=2)
print("written", path, os.path.getsize(path), "bytes")
PY
cat /root/.config/cyberstrike/cyberstrike.jsonc | head -20

echo "--- restart panel"
systemctl restart cyberstrike
sleep 8
systemctl is-active cyberstrike
curl -s -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:4096/global/health

echo "--- deployed inventory"
echo "opt:"; ls -l /opt/axmcp /opt/localmcp 2>/dev/null
echo "scripts: $(ls /root/*.py 2>/dev/null | wc -l) py files"
echo "engagements:"; ls /root/engagements
echo "=== DONE $(date -Is)"
touch /root/finalize.done
