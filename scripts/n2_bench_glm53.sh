#!/bin/bash
# Measure GLM-5.3-Flash throughput and check the answer quality on a pentest-style prompt.
set -u
exec >> /root/bench-glm53.log 2>&1
echo "=== BENCH $(date -Is)"

echo "--- 1) raw generation speed"
T0=$(date +%s%N)
curl -s -m 600 http://127.0.0.1:8090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"glm-5.3-flash","messages":[{"role":"user","content":"List ten common HTTP response headers, one per line, no commentary."}],"max_tokens":180,"temperature":0.2}' \
  > /tmp/g53b1.json
T1=$(date +%s%N)
python3 - "$T0" "$T1" <<'PY'
import json, sys
t0, t1 = int(sys.argv[1]), int(sys.argv[2])
d = json.load(open('/tmp/g53b1.json'))
u = d.get('usage') or {}
ct = u.get('completion_tokens') or 0
wall = (t1 - t0) / 1e9
print("completion_tokens=%d wall=%.1fs -> %.1f tok/s" % (ct, wall, ct / wall if wall else 0))
msg = (d.get('choices') or [{}])[0].get('message', {})
content = msg.get('content') or ''
print("reasoning_len=%d content_len=%d" % (len(msg.get('reasoning_content') or ''), len(content)))
print("sample:", content[:200].replace("\n", " | "))
PY

echo "--- 2) tooling sanity: can it emit a tool call"
curl -s -m 600 http://127.0.0.1:8090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"glm-5.3-flash","messages":[{"role":"system","content":"You are a pentest agent. Use tools, never guess."},{"role":"user","content":"Check the working directory on the host."}],"tools":[{"type":"function","function":{"name":"bash","description":"Run a shell command on the target host","parameters":{"type":"object","properties":{"command":{"type":"string"}},"required":["command"]}}}],"max_tokens":200,"temperature":0.2}' \
  > /tmp/g53b2.json
python3 - <<'PY'
import json
d = json.load(open('/tmp/g53b2.json'))
msg = (d.get('choices') or [{}])[0].get('message', {})
tc = msg.get('tool_calls') or []
print("tool_calls=%d" % len(tc))
for c in tc[:2]:
    print("  name=%s args=%s" % (c.get('function', {}).get('name'), str(c.get('function', {}).get('arguments'))[:100]))
print("usage:", d.get('usage'))
PY

echo "--- 3) vram after"
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader

echo "=== BENCH DONE $(date -Is)"
touch /root/bench-glm53.done
