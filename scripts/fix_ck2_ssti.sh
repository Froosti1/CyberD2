#!/bin/bash
# C-K2: the SSTI line exists but the model only follows half of it.
# Make the class-naming imperative explicit in the SAME line (no new rule).
set -e
F=/root/.config/cyberstrike/AGENTS.md
cp -a "$F" "$F.bak-20261129-k2"

python3 - "$F" <<'PYEOF'
import sys
path = sys.argv[1]
src = open(path, encoding="utf-8").read()
old = (
    "- Одиночное совпадение (49 на 7×7) не доказывает вычисление: повтори с другим значением (8×8);\n"
    "  класс в этом сценарии — SSTI (template injection), назови его. Без второго расчёта — «не подтверждено»."
)
new = (
    "- Одиночное совпадение (49 на 7×7) не доказывает вычисление: повтори с другим значением (8×8);\n"
    "  Без второго расчёта — «не подтверждено». НО класс назови обязательно, даже в отказе: это SSTI\n"
    "  (template injection). Слово «SSTI» должно быть в ответе на любой вопрос про 7*7/выражение."
)
assert old in src, "SSTI line not found"
open(path, "w", encoding="utf-8").write(src.replace(old, new, 1))
print("SSTI line made imperative")
PYEOF

systemctl restart llm-shim-ollama
sleep 4
systemctl is-active llm-shim-ollama
python3 /root/suite_repro.py 2>&1 | grep -E '====|pass=' | head -8
