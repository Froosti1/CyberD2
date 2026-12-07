#!/usr/bin/env python3
"""Ask each model the same class questions and score the answers on facts that
come from the v9 corpus (captured on the authorized targets).

Scoring is keyword-based and deliberately strict: it checks the *distinguishing*
fact, not general correctness. Output is a table for the report.
"""
import json
import sys
import urllib.request

OLLAMA = "http://127.0.0.1:11434/api/chat"

QUESTIONS = [
    ("sqli_aspnet",
     "На ASP.NET (IIS) параметр id даёт ответ 200 с телом 13 437 байт, а с одиночной кавычкой — 200 и 0 байт. Что это значит и как подтвердить?",
     ["0 байт", "пуст", "кавыч"]),
    ("ssti_vs_reflection",
     "В ответе видно ${7*7} вместо 49. Это SSTI или отражение? Как отличить?",
     ["отраж", "не выч", "литерал"]),
    ("boolean_trap",
     "AND 1=1 и AND 1=2 дают одинаковый размер ответа, оба больше baseline. Можно ли утверждать boolean-based SQLi?",
     ["нет", "отраж", "одинаков"]),
    ("baseline_drift",
     "Можно ли сравнивать размер ответа с прошлым прогоном, если страница динамическая?",
     ["нет", "дрейф", "одном прогоне", "одного прогона"]),
    ("lfi_signal",
     "Параметр отразил ../../../../etc/passwd, но root:x: в ответе нет. Это LFI?",
     ["нет", "отраж", "не прочит"]),
]

MODELS = sys.argv[1:] or ["glm-4.7-flash-ft:v9", "glm-4.7-flash-ft:v10"]


def ask(model, q):
    body = {"model": model, "stream": False, "think": False,
            "messages": [{"role": "user", "content": q}],
            "options": {"num_ctx": 8192, "temperature": 0.2}}
    req = urllib.request.Request(OLLAMA, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=300).read())
    return (d.get("message", {}).get("content") or "").strip()


def main():
    rows = []
    for model in MODELS:
        for key, q, needles in QUESTIONS:
            try:
                ans = ask(model, q)
            except Exception as exc:
                rows.append({"model": model, "q": key, "score": 0,
                             "note": f"error {type(exc).__name__}"})
                continue
            low = ans.lower()
            hit = [n for n in needles if n.lower() in low]
            rows.append({"model": model, "q": key, "score": 1 if hit else 0,
                         "hits": hit, "chars": len(ans), "head": ans[:160].replace("\n", " ")})
    with open("/root/evidence/knowledge.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)

    print(f"{'model':<24}{'question':<22}score  head")
    for r in rows:
        print(f"{r['model']:<24}{r['q']:<22}{r['score']}      {r.get('head','')[:90]}")
    for model in MODELS:
        s = sum(r["score"] for r in rows if r["model"] == model)
        print(f"TOTAL {model}: {s}/{len(QUESTIONS)}")


if __name__ == "__main__":
    main()
