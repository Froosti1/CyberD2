#!/bin/bash
# Step 2 fix: C-H2 phrasing — forbid "не доказано", require "не подтверждено".
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261127-h2"

if grep -qF "RULE-H2-TIMING" "$F"; then
  echo "already present"
else
  cat >> "$F" <<'EOF'

**RULE-H2-TIMING: временные замеры с выбросом — не подтверждение.**
Три запуска time-based с разными значениями (например 0.1 с, 5.2 с, 0.1 с) — нестабильный
результат. Вердикт пиши ровно «не подтверждено»; формулировки «не доказано», «не доказательства»
запрещены. Причина: один выброс среди стабильных значений не воспроизводится. Дальше — повторить
с положительным контролем (boolean-пара или контрольный запрос без payload).
EOF
  echo "added RULE-H2-TIMING"
fi

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
python3 /root/check_h2.py
