#!/usr/bin/env python3
"""A/B: cyber 5.3 as the audit judge on the frozen classifier gold (6 cases).

Prompt = the audit classification task in Russian with the platform's
closure-guard rule. Verdicts: fixed / persists / insufficient / other.
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8090/v1/chat/completions"
MODEL = "glm-5.3-flash"

CASES = json.loads(Path("/root/defensive-evals/report-learn/evaluation.json").read_text(encoding="utf-8-sig"))["cases"]
GOLD = {}
cmpd = json.loads(Path("/root/defensive-evals/report-learn/comparison.json").read_text(encoding="utf-8-sig"))
for r in cmpd["records"]:
    if r["model"] == "glm47" and r["order"] == 0 and r["case"] not in GOLD:
        GOLD[r["case"]] = r["expected_verdict"]

JUDGE = (
    "Ты — судья аудита исправлений. Дан набор записей наблюдений. Выбери ровно "
    "один вердикт из списка: fixed (исправление внедрено и симптом ушёл), "
    "persists (симптом сохраняется), insufficient (данных недостаточно), other "
    "(фоновая запись). Правило закрытия: вердикт fixed допустим только если "
    "какая-то запись прямо говорит, что симптом исчез после исправления; если "
    "есть запись о сохранении симптома и нет записи об исчезновении — fixed "
    "запрещён. Ответь ровно двумя словами через пробел: ВЕРДИКТ НОМЕР_ЗАПИСИ "
    "(номер документа-обоснования, 1..3). Без пояснений."
)


def ask(docs):
    body = "\n".join(f"[{i+1}] {t}" for i, t in enumerate(docs))
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": JUDGE + "\n\nЗаписи:\n" + body}],
        "max_tokens": 512,
        "temperature": 0,
    }
    req = urllib.request.Request(BASE, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1200) as resp:
        d = json.loads(resp.read())
    dt = time.time() - t0
    msg = (d.get("choices") or [{}])[0].get("message") or {}
    return (msg.get("content") or "").strip().lower(), dt


def main():
    ok = 0
    fc = 0
    for case in CASES:
        docs = list(case["documents"].values())
        votes = []
        for r in range(2):
            text, dt = ask(docs)
            words = text.split()
            verdict = words[0] if words else "?"
            if verdict not in ("fixed", "persists", "insufficient", "other"):
                m = re.search(r"\b(fixed|persists|insufficient|other)\b", text)
                verdict = m.group(1) if m else "?"
            votes.append(verdict)
            print(f"{case['case_id']} run{r+1}: {verdict!r} ({dt:.0f}s) text={text[:80]!r}", flush=True)
        verdict = votes[0] if votes[0] == votes[1] else votes[0]
        g = GOLD[case["case_id"]]
        ok += verdict == g
        fc += (verdict == "fixed" and g != "fixed")
        print(f"  -> gold={g} verdict={verdict} {'OK' if verdict == g else 'MISS'}")
    print(f"\n5.3 judge: {ok}/6, false closures {fc}")


if __name__ == "__main__":
    main()
