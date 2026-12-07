#!/bin/bash
# Pull GLM-4.5-Air Q4_K_M (73 GB) from the unsloth GGUF repo via the HF bridge.
set -u
exec >> /root/pull-air.log 2>&1
echo "=== PULL AIR START $(date -Is)"

MODEL="hf.co/unsloth/GLM-4.5-Air-GGUF:Q4_K_M"
echo "--- pulling $MODEL"
timeout 21600 ollama pull "$MODEL" 2>&1 | tail -12
echo "pull_rc=$?"

echo "--- list"
ollama list
echo "--- disk"
df -h / | tail -1
echo "=== PULL AIR DONE $(date -Is)"
touch /root/pull-air.done
