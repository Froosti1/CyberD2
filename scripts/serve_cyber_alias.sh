#!/bin/bash
# Serve the cyber model under the panel-registered alias glm-5.3-flash.
set -u
export LD_LIBRARY_PATH=/root/llama-src/build/bin
pkill -f 'llama-server' 2>/dev/null
sleep 4
nohup /root/llama-src/build/bin/llama-server \
  -m /root/models/syndicate/GLM-5.3-Flash-CYBER-IQ2_M.gguf \
  --host 127.0.0.1 --port 8090 -ngl 30 --tensor-split 1,1,1,1 -fa on \
  -c 32768 -t 20 --parallel 1 --jinja --no-webui --alias glm-5.3-flash \
  -ctk q8_0 -ctv q8_0 \
  > /tmp/llama_cyber4.log 2>&1 &
echo "SERVER_PID_$!"
sleep 240
curl -s -m 10 http://127.0.0.1:8090/health
echo
curl -s -m 10 http://127.0.0.1:8090/v1/models | python3 -c "import json,sys; print([m['id'] for m in json.load(sys.stdin)['data']])" 2>/dev/null
