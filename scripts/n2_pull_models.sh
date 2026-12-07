#!/bin/bash
# Pull the local-only model set: GLM-4.7-Flash first (19 GB smoke test), then GLM-4.5-Air Q4_K_M (73 GB).
set -u
exec >> /root/pull-models.log 2>&1
echo "=== PULL START $(date -Is)"

echo "--- 1) glm-4.7-flash"
timeout 7200 ollama pull glm-4.7-flash 2>&1 | tail -8
echo "flash_rc=$?"
ollama list

echo "--- 2) glm-4.5-air Q4_K_M from unsloth"
timeout 21600 ollama pull hf.co/unsloth/GLM-4.5-Air-GGUF:Q4_K_M 2>&1 | tail -10
echo "air_rc=$?"
ollama list
df -h / | tail -1

echo "=== PULL DONE $(date -Is)"
touch /root/pull-models.done
