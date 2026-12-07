#!/bin/bash
# Read-only survey: what changed on the server since 24.11 evening.
echo "=== uptime ==="
uptime -p; date -u

echo "=== services ==="
for s in cyberstrike llm-shim-ollama llm-shim-llama ollama llama-glm53 vulnlab nginx fail2ban; do
  echo -n "$s: "; systemctl is-active $s 2>/dev/null || echo no-unit
done

echo "=== timers ==="
systemctl list-timers --no-pager 2>/dev/null | grep -E 'cs-|NEXT' | head -6

echo "=== GPU ==="
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader

echo "=== disk ==="
df -h / | tail -1

echo "=== ollama tags (new/changed) ==="
ollama list | tail -n +2 | sort -k4

echo "=== files in /root modified since Nov 24 20:00 ==="
find /root -maxdepth 1 -type f -newermt '2026-11-24 20:00' -printf '%TY-%Tm-%Td %TH:%TM  %f\n' 2>/dev/null | sort | tail -40

echo "=== reports ==="
ls -t /root/reports/ 2>/dev/null | head -12

echo "=== recent datasets ==="
ls -td /root/datasets/*/ 2>/dev/null | head -8
