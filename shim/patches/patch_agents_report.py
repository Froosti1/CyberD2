#!/usr/bin/env python3
"""Pin the report_vulnerability argument contract in the panel system prompt.

Observed: v5 calls the tool natively with correct title/description/severity/
cvss/steps, but omits `recommendation`, and the call is rejected with
invalid_type. It also invented evidence ids instead of using evidence_ingest.
"""
import shutil
import time

P = "/root/.config/cyberstrike/AGENTS.md"

BLOCK = """
Контракт `report_vulnerability` (иначе вызов отклоняется как invalid arguments):

    title                string   обязателен
    description          string   обязателен
    recommendation       string   ОБЯЗАТЕЛЕН — конкретные меры исправления
    severity             string   critical | high | medium | low | info
    cwe_id               string   например CWE-79
    cvss_score           number   например 6.1
    evidence_request_ids array    ТОЛЬКО реальные id из вывода evidence_ingest.py
    steps_to_reproduce   string   нумерованные шаги

Запрещено выдумывать `evidence_request_ids`: id берутся из JSON-поля ids, которое вернул `/root/evidence_ingest.py`. Если id нет — сначала вызови evidence_ingest, потом регистрируй. Если инструмент ответил invalid arguments, исправь недостающее поле один раз; повторять тот же вызов с теми же аргументами запрещено.
"""

src = open(P, encoding="utf-8").read()
shutil.copy2(P, f"{P}.bak-rv-{time.strftime('%Y%m%d-%H%M%S')}")

if "Контракт `report_vulnerability`" not in src:
    i = src.find("\n10. **Вердикт по отражению")
    if i < 0:
        i = len(src)
    src = src[:i] + "\n" + BLOCK.strip("\n") + "\n" + src[i:]

open(P, "w", encoding="utf-8").write(src)
print("contract:", "recommendation       string" in src)
