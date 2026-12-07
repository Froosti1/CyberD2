#!/bin/bash
# Roll back the duplicate RULE-CONTRADICTION block (it interfered with C-K3).
# The compact RULE-NUMBERS already contains the contradiction line.
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261128-uncontradict"
cp -a "$F.bak-20261127-cclass" "$F"
grep -c 'RULE-CONTRADICTION' "$F" || echo "RULE-CONTRADICTION removed"
grep -c 'RULE-PHRASING' "$F"
systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
