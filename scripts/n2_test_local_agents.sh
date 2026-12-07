#!/bin/bash
set -u
export HOME=/root
CS=/usr/lib/node_modules/@cyberstrike-io/cyberstrike/bin/cyberstrike
cd /root || exit 1
P='Call the bash tool exactly once with command "pwd". Then answer with only the raw output of that command.'

echo "=== TEST A (glm-4.7-flash, fast) $(date -Is)"
timeout 240 "$CS" run -m ollama-local/glm-4.7-flash:latest "$P" 2>&1 | tail -30
echo "=== TEST A rc=$?"

echo "=== TEST B (glm-5.3-flash, 320B MoE) $(date -Is)"
timeout 480 "$CS" run -m llama-local/glm-5.3-flash "$P" 2>&1 | tail -30
echo "=== TEST B rc=$?"
echo "=== LOCAL AGENT TESTS DONE $(date -Is)"
