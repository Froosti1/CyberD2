#!/bin/bash
# Stop the cyber experiment, restore the battle environment.
set -u
pkill -f mission_run 2>/dev/null
pkill -f 'llama-server' 2>/dev/null
sleep 4
systemctl start ollama
sleep 10
systemctl is-active ollama
curl -s -m 300 http://127.0.0.1:11434/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-4.7-flash-cyber:latest","messages":[{"role":"user","content":"Ответь одним словом: на связи?"}],"stream":false,"options":{"num_predict":300,"temperature":0}}' \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print('battle:', repr((d.get('message') or {}).get('content','')[:40]))" 2>/dev/null
systemctl is-active cyberstrike llm-shim-ollama llm-shim-llama
