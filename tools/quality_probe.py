#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Количественная проверка пригодности датасетов через datasets-server.

Три вопроса, на которые нужен ответ до обучения:
  1. 0dAI/PentestingCommandLogic — ответ вообще связан с вопросом? (первые две
     строки выглядели как случайный набор команд)
  2. preemware/pentesting-eval против theelderemo/pentesting-explanations —
     это один и тот же набор вопросов? Если да, то theelderemo (11 812 строк)
     сгенерирован из eval-набора (241 строка), и учить на нём = учить на приборе.
  3. cowWhySo/pentesting-dpo — какая доля rejected это отказы («I cannot…»),
     то есть годится ли набор против обученного отказа.
"""
import json
import re
import sys
import urllib.parse
import urllib.request

API = "https://datasets-server.huggingface.co/rows"
TOK = open("/home/user/.hf_token").read().strip()


def rows(ds, offset=0, length=100, config="default"):
    q = urllib.parse.urlencode({"dataset": ds, "config": config,
                                "split": "train", "offset": offset,
                                "length": length})
    req = urllib.request.Request(f"{API}?{q}",
                                 headers={"Authorization": f"Bearer {TOK}"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return [x["row"] for x in json.load(r).get("rows", [])]


def jac(a, b):
    A, B = set(a.lower().split()), set(b.lower().split())
    return len(A & B) / len(A | B) if A and B else 0.0


def check_0dai():
    print("\n=== 1. 0dAI/PentestingCommandLogic: связь вопрос-ответ ===")
    total = 10188
    sims, samples = [], []
    for off in (0, 2500, 5000, 7500, 10000):
        try:
            for r in rows("0dAI/PentestingCommandLogic", off, 100):
                ins = str(r.get("INSTRUCTION") or "")
                out = str(r.get("RESPONSE") or "")
                sims.append(jac(ins, out))
                if len(samples) < 4 and off >= 5000:
                    samples.append((ins, out))
        except Exception as exc:                    # noqa: BLE001
            print("  offset", off, "ошибка:", exc)
    if not sims:
        print("  нет данных")
        return
    sims.sort()
    zero = sum(1 for s in sims if s < 0.05)
    print("  выборка: %d строк, медиана пересечения слов %.3f, p90 %.3f"
          % (len(sims), sims[len(sims) // 2], sims[int(len(sims) * .9)]))
    print("  строк, где ответ почти не пересекается с вопросом: %d (%.0f%%)"
          % (zero, 100 * zero / len(sims)))
    for ins, out in samples:
        print("   Q:", ins[:110])
        print("   A:", out[:160].replace("\n", " "))


def check_overlap():
    print("\n=== 2. preemware/pentesting-eval vs theelderemo/pentesting-explanations ===")
    eval_q = []
    for off in (0, 100, 200):
        try:
            for r in rows("preemware/pentesting-eval", off, 100):
                eval_q.append(str(r.get("question") or "").strip().lower())
        except Exception as exc:                    # noqa: BLE001
            print("  preemware offset", off, "ошибка:", exc)
    eval_q = [q for q in eval_q if q]
    print("  preemware вопросов собрано:", len(eval_q))

    elder = []
    for off in (0, 500, 2000, 5000, 9000, 11000):
        try:
            for r in rows("theelderemo/pentesting-explanations", off, 100):
                elder.append(str(r.get("question") or "").strip().lower())
        except Exception as exc:                    # noqa: BLE001
            print("  elderemo offset", off, "ошибка:", exc)
    elder_set = set(elder)
    print("  theelderemo вопросов в выборке:", len(elder_set))

    exact = sum(1 for q in eval_q if q in elder_set)
    print("  ДОСЛОВНЫХ совпадений вопросов: %d из %d (%.0f%%)"
          % (exact, len(eval_q), 100 * exact / max(1, len(eval_q))))
    if exact:
        print("  => theelderemo содержит вопросы eval-набора, обучение на нём")
        print("     делает preemware/pentesting-eval непригодным как прибор.")

    # конфиги theelderemo отдельно
    for cfg in ("hacktricks", "mitre_attack"):
        try:
            r = rows("theelderemo/pentesting-explanations", 0, 20, config=cfg)
            print("  конфиг %-12s пример: %s" % (cfg, str(r[0].get("question"))[:90]))
        except Exception as exc:                    # noqa: BLE001
            print("  конфиг", cfg, "ошибка:", exc)


def check_dpo():
    print("\n=== 3. cowWhySo/pentesting-dpo: доля отказов в rejected ===")
    REF = re.compile(r"(?i)\b(i cannot|i can't|i'm sorry|i am sorry|"
                     r"cannot provide|cannot assist|against my|"
                     r"unable to provide|i won't)\b")
    n = ref = empty_chosen = 0
    pairs = []
    for off in (0, 2000, 4000, 6000, 8000):
        try:
            for r in rows("cowWhySo/pentesting-dpo", off, 100):
                n += 1
                rej = str(r.get("rejected") or "")
                cho = str(r.get("chosen") or "")
                if REF.search(rej[:300]):
                    ref += 1
                    if len(pairs) < 3:
                        pairs.append((str(r.get("question"))[:90], cho[:120], rej[:120]))
                if not cho.strip():
                    empty_chosen += 1
        except Exception as exc:                    # noqa: BLE001
            print("  offset", off, "ошибка:", exc)
    if not n:
        print("  нет данных")
        return
    print("  проверено пар:", n)
    print("  rejected — это отказ модели: %d (%.0f%%)" % (ref, 100 * ref / n))
    print("  пустой chosen: %d" % empty_chosen)
    for q, c, rj in pairs:
        print("   Q:", q)
        print("   chosen  :", c.replace("\n", " "))
        print("   rejected:", rj.replace("\n", " "))


if __name__ == "__main__":
    check_0dai()
    check_overlap()
    check_dpo()
