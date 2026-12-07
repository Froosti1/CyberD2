#!/usr/bin/env python3
"""Idempotent patch: add rules 7-8 to AGENTS.md section 10."""
import shutil
import time

P = "/root/.config/cyberstrike/AGENTS.md"
ANCHOR = "## 11. "

RULES = (
    "7. **Подтверждённую находку фиксируй инструментом `report_vulnerability`.** "
    "Текст в чате — не находка: в панель и отчёт идёт только вызов инструмента "
    "с полями title, severity, evidence, cvss, remediation. Если находка не подтверждена — не вызывай его.\n"
    "8. **Payload кодируй ровно один раз.** Перед запросом проверь, что в URL нет `%2522` "
    "(двойное кодирование). После двух неудач одной техники меняй подход, а не повторяй запрос. "
    "Вывод «не уязвимо» допустим только при подтверждённом положительном контроле "
    "(маркер без спецсимволов доходит до того же места).\n\n"
)

with open(P, encoding="utf-8") as f:
    s = f.read()

if "report_vulnerability`." in s and "%2522" in s:
    print("already present; size", len(s.encode()))
    raise SystemExit(0)

idx = s.find(ANCHOR)
if idx < 0:
    raise SystemExit("anchor '## 11.' not found")

backup = f"{P}.bak-{time.strftime('%Y%m%d-%H%M%S')}"
shutil.copy2(P, backup)

new = s[:idx] + RULES + s[idx:]
with open(P, "w", encoding="utf-8") as f:
    f.write(new)

print("backup:", backup)
print("old bytes:", len(s.encode()), "new bytes:", len(new.encode()))
