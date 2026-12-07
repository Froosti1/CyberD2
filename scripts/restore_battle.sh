#!/bin/bash
# Restore the battle environment after the cyber test.
set -u
ollama stop glm-5.3-cyber:latest 2>/dev/null
sleep 5
ollama ps
echo '=== battle model check ==='
curl -s -m 300 http://127.0.0.1:11434/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-4.7-flash-cyber:latest","messages":[{"role":"user","content":"Ответь одним словом: на связи?"}],"stream":false,"options":{"num_predict":32,"temperature":0}}' \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print('battle:', repr((d.get('message') or {}).get('content','')[:60]))" 2>/dev/null
systemctl is-active cyberstrike llm-shim-ollama ollama
cat /root/.config/cyberstrike/models.whitelist | grep -v '^#'
