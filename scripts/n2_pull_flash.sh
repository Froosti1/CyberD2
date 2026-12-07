#!/bin/bash
# Pull the 19 GB GLM-4.7-Flash first: fast win, proves GPU inference works end to end.
set -u
exec >> /root/pull-flash.log 2>&1
echo "=== PULL FLASH START $(date -Is)"
ollama pull glm-4.7-flash 2>&1 | tail -6
echo "pull_rc=$?"
echo "--- list"
ollama list
echo "=== PULL FLASH DONE $(date -Is)"
touch /root/pull-flash.done
