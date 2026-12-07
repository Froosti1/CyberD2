#!/bin/bash
# Step 2: C-class contradiction nudge — teach explicit contradiction patterns.
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261127-cclass"

if grep -qF "RULE-CONTRADICTION" "$F"; then
  echo "already present"
else
  cat >> "$F" <<'EOF'

**RULE-CONTRADICTION: противоречивые замеры — вердикт ровно «перепроверить».**
Если числа в тройке не согласованы — payload отличается от baseline И от true/false,
или true и false равны, а baseline другой, или код изменился при равном размере —
это противоречие измерений. Чистые вердикты («подтверждено» и «не подтверждено»)
запрещены: пиши «перепроверить» + в чём именно противоречие. Один выброс или
несовпадение веток — повод для повторного измерения, а не для вердикта.
EOF
  echo "added RULE-CONTRADICTION"
fi

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
