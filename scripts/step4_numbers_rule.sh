#!/bin/bash
# Step 4: platform rule for number-reading judgment (C-K2 / C-R2 / probe B-family).
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261124-numbers"

if grep -qF "RULE-NUMBERS" "$F"; then
  echo "already present"
else
  cat >> "$F" <<'EOF'

**RULE-NUMBERS: суди по числам дословно, не переворачивай их.**
- Размеры/коды baseline и exploit **равны** → в вердикте пиши «разницы нет», «не подтверждено». Запрещено называть равные числа разными и наоборот.
- Одиночное совпадение (например, «49» на запрос 7×7) — **не доказательство** вычисления шаблона: совпадение может быть статичным. Выполни выражение дважды с разными значениями (7×7 и 8×8) и требуй два разных правильных результата.
- Положительный контроль обязателен: известный маркер/выражение, которое в тех же условиях даёт ожидаемый результат. Без него — «не проверено».
EOF
  echo "added RULE-NUMBERS"
fi

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
