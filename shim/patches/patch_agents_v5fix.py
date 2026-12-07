#!/usr/bin/env python3
"""Remove sub-agent scaffolding from the panel prompt and complete the
report_vulnerability contract (field `poc` is required by the schema).

Evidence: with 23 tools advertised the model still called `task` (the panel
executes it regardless of the advertised list) and derailed into a sub-agent;
it also invented a scope verdict via scope_check and then refused to register
the finding. Both behaviours trace back to scaffolding text in AGENTS.md.
"""
import re
import shutil
import time

P = "/root/.config/cyberstrike/AGENTS.md"

src = open(P, encoding="utf-8").read()
shutil.copy2(P, f"{P}.bak-v5fix-{time.strftime('%Y%m%d-%H%M%S')}")

kept = []
removed = 0
for line in src.split("\n"):
    if re.search(r"\btask\b|подагент|subagent|sub-agent|scope_check", line, re.I):
        removed += 1
        continue
    kept.append(line)
src = "\n".join(kept)

if "poc                  string" not in src:
    anchor = "    steps_to_reproduce   string   нумерованные шаги"
    if anchor in src:
        src = src.replace(anchor, anchor + "\n    poc                  string   ОБЯЗАТЕЛЕН — curl-запрос или шаги PoC", 1)

if "Все поля контракта обязательны" not in src:
    anchor2 = "Запрещено выдумывать `evidence_request_ids`"
    i = src.find(anchor2)
    if i >= 0:
        src = src[:i] + "Все поля контракта обязательны; отсутствие любого из них — отказ инструмента.\n\n" + src[i:]

open(P, "w", encoding="utf-8").write(src)

print("removed_lines:", removed)
print("poc:", "poc                  string" in src)
print("task_left:", len(re.findall(r"\btask\b", src, re.I)))
