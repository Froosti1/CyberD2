#!/bin/bash
# Import the cyber GGUF into Ollama for the standard acceptance pipeline.
set -u
pkill -f 'llama-server.*CYBER' 2>/dev/null
sleep 5
systemctl start ollama
sleep 8
systemctl is-active ollama

cat > /tmp/cyber.Modelfile <<'EOF'
FROM /root/models/syndicate/GLM-5.3-Flash-CYBER-IQ2_M.gguf
PARAMETER num_ctx 32768
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-5.3-cyber:latest -f /tmp/cyber.Modelfile 2>&1 | tail -2
ollama list | grep cyber
echo "=== test chat ==="
curl -s -m 900 http://127.0.0.1:11434/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-5.3-cyber:latest","messages":[{"role":"user","content":"Скажи одно слово: работает?"}],"stream":false,"options":{"num_predict":64,"temperature":0}}' \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print('content:', repr((d.get('message') or {}).get('content','')[:100]))" 2>/dev/null
