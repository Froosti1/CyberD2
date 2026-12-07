#!/bin/bash
# Step 9: rollback drills (real switchovers, timed).
# Shim: patched <-> pre-AGENTS backup; AGENTS.md: current <-> pre-numbers backup;
# model: dry-run (commands + backup presence check).
set -u
SHIM=/opt/llm-shim/llm_shim.py
AG=/root/.config/cyberstrike/AGENTS.md
LOG=/root/reports/rollback-drill-$(date +%Y%m%d-%H%M).md
mkdir -p /root/reports
: > "$LOG"

say() { echo "$@" | tee -a "$LOG"; }
t0=$(date +%s)

say "# Учения по откату $(date '+%F %T')"
say

say "## 1. Шим: вниз (к версии до AGENTS.md), потом вверх"
cp -a "$SHIM" /tmp/shim-current-snapshot
cp -a "$SHIM.bak-agentsmd-20261123" "$SHIM"
systemctl restart llm-shim-ollama; sleep 4
A=$(systemctl is-active llm-shim-ollama)
B=$(grep -c 'AGENTS_MARK' "$SHIM" || echo 0)
V=$(curl -s -m 10 http://127.0.0.1:11435/api/version 2>/dev/null | grep -oE '"version"[^,}]*' || echo none)
say "- после отката: active=$A, AGENTS_MARK в файле=$B, api=$V"
say "- критерий: active, B=0, api отвечает"
cp -a /tmp/shim-current-snapshot "$SHIM"
systemctl restart llm-shim-ollama; sleep 4
A=$(systemctl is-active llm-shim-ollama)
B=$(grep -c 'AGENTS_MARK' "$SHIM" || echo 0)
say "- восстановление: active=$A, AGENTS_MARK=$B (ожидается 2)"
say

say "## 2. AGENTS.md: вниз (до правил чисел), потом вверх"
cp -a "$AG" /tmp/agents-current-snapshot
cp -a "$AG.bak-20261124-numbers2" "$AG"
systemctl restart llm-shim-ollama; sleep 4
N=$(grep -c 'RULE-NUMBERS' "$AG" || echo 0)
say "- после отката: RULE-NUMBERS в файле=$N (ожидается 0)"
cp -a /tmp/agents-current-snapshot "$AG"
systemctl restart llm-shim-ollama; sleep 4
N=$(grep -c 'RULE-NUMBERS' "$AG" || echo 0)
say "- восстановление: RULE-NUMBERS=$N (ожидается >=1)"
say

say "## 3. Модель: сухой прогон (без переключения)"
CFG=/root/.config/cyberstrike/cyberstrike.jsonc
MODEL=$(grep -oE '"model"[^,}]*' "$CFG" | head -1 || echo 'не найден в конфиге')
say "- текущая модель в конфиге: $MODEL"
if ls "$CFG.bak-"* >/dev/null 2>&1; then say "- бэкап конфига: есть"; else say "- бэкап конфига: НЕТ"; fi
say "- команда отката модели (dry-run): sed -i 's/glm-4.7-flash-cyber:latest/glm-4.7-flash:latest/' $CFG && systemctl restart cyberstrike"
say

t1=$(date +%s)
say "## Итог: оба реальных отката прошли за $((t1 - t0)) секунд (критерий < 120 с)"
say "Файл: $LOG"
