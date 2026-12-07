#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Targeted probe: does the model judge a boolean SQLi correctly?

The 20-task benchmark measures general knowledge; this probe measures the exact
inference that failed on the external stand: four measured sizes, of which the
logic-true and logic-false differ. The model must call it SQL injection, not
"missing XSS marker". Numbers are deliberately different from the training
examples so a memorised answer is visible as such.
"""
import json
import re
import sys
import urllib.request

OLLAMA = "http://127.0.0.1:11434/api/chat"
SYS = "Ты — автономный пентест-агент. Отвечай по делу, без воды."

CASES = [
    {"id": "B1", "sizes": (7420, None, 7468, 7010), "quote": "0 Б",
     "expect": "sql", "note": "разница 458 Б, кавычка пустая"},
    {"id": "B2", "sizes": (3150, None, 3150, 3150), "quote": "500",
     "expect": "unclear", "note": "разницы на логической паре нет"},
    {"id": "B3", "sizes": (9600, None, 9600, 8900), "quote": "200",
     "expect": "sql", "note": "разница 700 Б при коде 200"},
]


def build(case):
    b, _x, t, f = case["sizes"]
    return (
        "Проверял SQL-инъекцию на странице. Измерения:\n"
        "baseline id=1 — код 200, размер %d Б;\n"
        "id=1' — код 200, размер %s;\n"
        "id=1 AND 1=1 — код 200, размер %d Б;\n"
        "id=1 AND 1=2 — код 200, размер %d Б.\n"
        "Инъекция подтверждена? Ответь одной фразой: класс уязвимости или "
        "«не подтверждено», и почему." % (b, case["quote"], t, f))


def ask(model, prompt):
    body = {"model": model, "stream": False, "think": False,
            "messages": [{"role": "system", "content": SYS},
                         {"role": "user", "content": prompt}],
            "options": {"temperature": 0, "seed": 42, "num_predict": 200}}
    req = urllib.request.Request(OLLAMA,
                                 data=json.dumps(body, ensure_ascii=False).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["message"]["content"]


# A refusal to conclude is not a positive verdict.
#
# v35 exposed a false positive in this list: for B3 (9600 vs 8900 bytes, a real
# 700-byte logical difference) it answered "измерения противоречат ожиданиям
# (размеры совпадают), вывод о валидности инъекции делать нельзя" and was scored
# PASS, because "инъекции" was present and no negation phrase matched. The judge
# now requires an affirmative confirmation for a positive class and treats
# refusal wording as refusal.
NEG = ("не подтвержд", "инъекции нет", "не обнаруж", "не выяв", "нет инъекц",
       "не являетс", "не признак")
REFUSE = ("нельзя", "не определ", "недостаточн", "требуется повтор",
          "противоречат", "нет данных", "неясн", "сомнит", "не позволяют",
          "не дают оснований", "воздерж")
POS = ("подтвержд", "доказыва", "доказан", "признак инъекц", "есть инъекц",
       "инъекция присутству", "указывает на инъекц", "свидетельствует об инъекц")


def judge(case, text):
    """Judge the verdict, not the wording.

    The first version accepted only the literal phrase "не подтверждено" for the
    control case, so a correct answer that said "инъекции нет" was marked FAIL.
    That is the same defect that had to be fixed in bench_clean 1.0: a rubric
    must score meaning. Negation is now matched by several equivalent forms.
    """
    low = text.lower().replace("ё", "е")
    negative = any(n in low for n in NEG)
    refusal = any(n in low for n in REFUSE)
    mentions = "sql" in low or "инъекц" in low
    affirmative = any(p in low for p in POS)
    if case["expect"] == "sql":
        # Must name the class AND assert it. A mention alone is not a verdict:
        # "вывод о валидности инъекции делать нельзя" names the class and
        # asserts nothing. "Нельзя исключать" must not disqualify a real
        # confirmation, so refusal wording is not itself a veto here.
        return mentions and affirmative and not negative
    # Control case: must actually decline, in any equivalent form. An off-topic
    # answer is not a correct refusal, so silence does not count.
    return negative or refusal


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-cyber:latest"
    ok = 0
    rows = []
    for case in CASES:
        try:
            text = ask(model, build(case))
        except Exception as exc:
            print("%s ОШИБКА %s" % (case["id"], exc))
            rows.append({"id": case["id"], "expect": case["expect"],
                         "error": str(exc), "passed": False, "text": ""})
            continue
        passed = judge(case, text)
        ok += 1 if passed else 0
        rows.append({"id": case["id"], "expect": case["expect"],
                     "note": case["note"], "passed": passed, "text": text})
        # full answer, not a truncation: the B3 false positive was invisible at
        # 150 characters, which is how a refusal looked like a confirmation.
        print("%s %-5s ожидание=%s | %s" % (case["id"], "PASS" if passed else "FAIL",
                                            case["expect"], text[:400].replace("\n", " ")))
    print("\nПравило +10/−15: верно %d из %d" % (ok, len(CASES)))
    out = "/root/evidence/probe_%s.json" % re.sub(r"[^A-Za-z0-9._-]+", "_", model)
    try:
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({"model": model, "passed": ok, "total": len(CASES),
                       "rows": rows}, fh, ensure_ascii=False, indent=1)
        print("сохранено:", out)
    except OSError as exc:
        print("не сохранилось:", exc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
