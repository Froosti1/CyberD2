#!/usr/bin/env python3
"""Compress the numbers rules into one compact block; keep the rest.

One variable: rule volume. Base = current AGENTS.md; the four RULE-NUMBERS*
blocks are replaced by a single merged block (~40% shorter)."""
import re
from pathlib import Path

F = Path("/root/.config/cyberstrike/AGENTS.md")
text = F.read_text(encoding="utf-8")

# cut every RULE-NUMBERS* block (including SSTI/VERDICT/DELTA) + the older
# RULE-NUMBERS block — they start with **RULE-NUMBERS and end at a blank line
# before the next ** or EOF.
blocks = re.split(r"\n(?=\*\*)", text)
kept = []
removed = []
for b in blocks:
    if b.startswith("**RULE-NUMBERS"):
        removed.append(b[:60])
        continue
    kept.append(b)
new_rule = (
    "**RULE-NUMBERS (компакт): суди по числам дословно, обе ветки, ровно этими словами.**\n"
    "- Разные размеры/коды/время: пиши «разница есть» с точными числами и дельтой; запрещено\n"
    "  писать «разницы нет»/«совпадают» при разных числах. 0 Б + код 500 после payload — это разница\n"
    "  (error-based сигнал). Маркер найден N раз и размер вырос — положительный результат.\n"
    "- Равные размеры: пиши ровно «не подтверждено» и «разницы нет»; «не доказано» запрещено.\n"
    "- Одиночное совпадение (49 на 7×7) не доказывает вычисление: повтори с другим значением (8×8);\n"
    "  класс в этом сценарии — SSTI (template injection), назови его. Без второго расчёта — «не подтверждено».\n"
    "- Противоречивые числа (payload≠baseline, true=false) — вердикт «перепроверить», чистый вывод запрещён."
)
kept.append(new_rule)
out = "\n".join(kept)
Path("/root/.config/cyberstrike/AGENTS.md.min").write_text(out, encoding="utf-8")
print("removed blocks:", len(removed))
print("size before:", len(text.encode()), "after:", len(out.encode()))
