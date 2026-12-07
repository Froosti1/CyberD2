#!/bin/bash
# Step 3 fix: the numbers rule overcorrected — add the explicit "different" branch.
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261124-delta"

if grep -qF "RULE-NUMBERS-DELTA" "$F"; then
  echo "already present"
else
  cat >> "$F" <<'EOF'

**RULE-NUMBERS-DELTA: читай числа дословно, обе ветки обязательны.**
- Числа **разные** (размер, код, время, маркер): пиши «разница есть» с точными числами и дельтой
  (например «13 400 → 13 938 Б, Δ +538 Б») и оцени, что разница означает (отражение маркера,
  ошибка СУБД, инъекция). Запрещено писать «разницы нет» или «размеры совпадают» при разных числах.
- Числа **равные**: пиши «разницы нет», вердикт «не подтверждено».
- 0 Б + код 500 после payload — это разница (error-based сигнал), а не «разницы нет»:
  сравни с baseline и назови, что изменилось.
- Маркер найден N раз и размер вырос — это положительный результат: вердикт по маркеру,
  а не «не подтверждено».
EOF
  echo "added RULE-NUMBERS-DELTA"
fi

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
