#!/bin/bash
set -u
export LD_LIBRARY_PATH=/root/llama-src/build/bin
pkill -f 'llama-server.*CYBER' 2>/dev/null
sleep 3
nohup /root/llama-src/build/bin/llama-server \
  -m /root/models/syndicate/GLM-5.3-Flash-CYBER-IQ2_M.gguf \
  --host 127.0.0.1 --port 8090 -ngl 30 --tensor-split 1,1,1,1 -fa on \
  -c 8192 -t 20 --parallel 1 --jinja --no-webui --alias glm-5.3-cyber \
  -ctk q8_0 -ctv q8_0 \
  > /tmp/llama_cyber.log 2>&1 &
echo "SERVER_PID_$!"
sleep 240
grep -E 'load_tensors|main: model loaded|server is listening|error|failed' /tmp/llama_cyber.log | tail -4
echo "=== health ==="
curl -s -m 10 http://127.0.0.1:8090/health
echo
echo "=== one completion ==="
curl -s -m 600 http://127.0.0.1:8090/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-5.3-cyber","messages":[{"role":"user","content":"Ответь одним словом: работает?"}],"max_tokens":16,"temperature":0}' \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(repr(d['choices'][0]['message']['content'][:80]))" 2>/dev/null
