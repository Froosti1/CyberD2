#!/bin/bash
# Revert the C-K2 SSTI imperative edit (the only rule change between the
# good night (XSS 8/8) and the degraded night (2-3/8)). Measured one-variable.
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261130-un-k2"
cp -a "$F.bak-20261129-k2" "$F"
grep -c 'Слово «SSTI» должно быть' "$F" || echo "SSTI-imperative removed"
systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
