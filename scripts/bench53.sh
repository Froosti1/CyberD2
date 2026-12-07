#!/bin/bash
# Measure GLM-5.3-Flash on the same 20 tasks as the GLM-4.7 family.
#
# GLM-5.3 is served by llama-server (port 8090) from its own unit, which has
# Conflicts=ollama.service, so the two cannot run at the same time. This script
# switches cleanly, waits for readiness, runs one full pass, then restores ollama.
#
# Usage: bench53.sh [runs]
set -u
RUNS="${1:-1}"
LOG=/root/bench53.log
exec >"$LOG" 2>&1
set -x

systemctl stop ollama
sleep 5
systemctl start llama-glm53.service

# readiness: 112 s was measured on this host, allow 260 s
for i in $(seq 1 52); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8090/health 2>/dev/null)
  [ "$code" = "200" ] && break
  sleep 5
done
echo "health=$code after $i checks"

cd /root || exit 1
python3 bench_openai.py --runs "$RUNS" --max-tokens 1024 --outdir /root/evidence/frozen53

systemctl stop llama-glm53.service
sleep 5
systemctl start ollama
sleep 8
systemctl is-active ollama
echo BENCH53 DONE
