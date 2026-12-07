#!/bin/bash
# Restart the AIPAF API on the current venv install, reusing the stored vault key.
set -u
. /root/.aipaf_vault_env
pkill -f 'uvicorn aipaf[.]api[.]app' 2>/dev/null && sleep 3
cd /root/.local/share/aipaf || exit 1
setsid nohup env \
  AIPAF_CONFIG=/root/.local/share/aipaf/config/aipaf.yaml \
  AIPAF_VAULT_KEY="$AIPAF_VAULT_KEY" \
  /root/.local/share/aipaf/current/venv/bin/python -m uvicorn aipaf.api.app:app \
  --host 127.0.0.1 --port 8001 --no-access-log --proxy-headers --forwarded-allow-ips=127.0.0.1 \
  > /root/aipaf_api.log 2>&1 < /dev/null &
sleep 8
curl -s -m 5 http://127.0.0.1:8001/health
echo
pgrep -af 'uvicorn aipaf[.]api[.]app' | cut -c1-80
