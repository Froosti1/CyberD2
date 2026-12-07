#!/bin/bash
set -u
systemctl stop llama-glm53 2>/dev/null
pkill -f 'llama-server.*gguf' 2>/dev/null
for i in $(seq 1 20); do
  v=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | awk '{s+=$1} END{print s+0}')
  echo "vram=$v"
  [ "$v" -lt 4000 ] && break
  sleep 3
done
curl -s -m 300 http://127.0.0.1:11435/api/generate -d '{"model":"glm-4.7-flash:latest","prompt":"ok","stream":false,"think":false,"keep_alive":"10m","options":{"num_predict":4}}' | head -c 200
echo
cd /root && timeout 240 cyberstrike run -m ollama-local/glm-4.7-flash:latest --format json --title probe-schema "Выполни ровно один bash-вызов: echo probe-ok. Затем ответь одним словом: готово." > /root/probe-schema.json 2>&1
echo "rc=$?"
wc -l /root/probe-schema.json
grep -o '"type":"[a-z-]*"' /root/probe-schema.json | sort | uniq -c | sort -rn | head -20
