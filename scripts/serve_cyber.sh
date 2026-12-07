#!/bin/bash
# Serve the cyber IQ2_M on port 8090 (partial offload like the base glm53).
set -u
export LD_LIBRARY_PATH=/root/llama-src/build/bin

systemctl stop ollama
sleep 5
nohup /root/llama-src/build/bin/llama-server \
  -m /root/models/syndicate/GLM-5.3-Flash-CYBER-IQ2_M.gguf \
  --host 127.0.0.1 --port 8090 -ngl 35 --tensor-split 1,1,1,1 -fa on \
  -c 81920 -t 20 --parallel 1 --jinja --no-webui --alias glm-5.3-cyber \
  > /tmp/llama_cyber.log 2>&1 &
echo "SERVER_PID_$!"
sleep 180
tail -5 /tmp/llama_cyber.log
echo "=== health ==="
curl -s -m 10 http://127.0.0.1:8090/health
echo
echo "=== one completion ==="
curl -s -m 300 http://127.0.0.1:8090/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-5.3-cyber","messages":[{"role":"user","content":"Ответь одним словом: работает?"}],"max_tokens":20,"temperature":0}' \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['choices'][0]['message']['content'][:100])" 2>/dev/null
