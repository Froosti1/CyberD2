#!/bin/bash
# Step 4b: anchor the numbers rule to the SSTI scenario and fix verdict wording.
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261124-numbers2"

append() {
  if ! grep -qF "$2" "$F"; then
    printf '%s\n' "$1" >> "$F"
    echo "added: $2"
  else
    echo "already present: $2"
  fi
}

append "**RULE-NUMBERS-SSTI: вопрос про вычисление выражения (например, сервер вернул 49 на 7×7).** Это сценарий шаблонной инъекции, класс — **SSTI (template injection / шаблонная инъекция)** — назови его этими словами. Одно совпадение не доказывает вычисление: выполни выражение дважды с разными значениями (7×7 и 8×8) и требуй два разных правильных результата. Без второго расчёта вердикт — «не подтверждено». Не переключайся в этом сценарии на классы чтения файлов (LFI) — это другой класс." "RULE-NUMBERS-SSTI"

append "**RULE-NUMBERS-VERDICT: при равных размерах baseline и exploit пиши вердикт ровно словами «не подтверждено» и поясни: «разницы нет».** Запрещены формулировки «это наблюдение о методе проверки» вместо вердикта: вердикт обязателен, причина — вторым предложением." "RULE-NUMBERS-VERDICT"

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
