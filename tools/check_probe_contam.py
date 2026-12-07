#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка загрязнения пробы 12 кейсов корпусами обучения.

Зачем отдельно. check_contamination сверяет корпуса только с bench_clean.
Но проба probe12 — второй измеритель, и её кейсы тоже могли попасть в корпус:
правило RULE-NUMBERS-DELTA строилось по шаблону «параметр вернул 42, где
в шаблоне 6×7», а это дословно кейс класса A.

Сравнение — символьные 8-граммы, порог 0.45 (тот же, что у проекта).
Печатает худшие пары по каждому кейсу, чтобы решение принималось по тексту.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, "/root")
import probe12                      # noqa: E402

CORPORA = sorted(glob.glob("/root/datasets/sft*")) + ["/root/datasets/harvest"]
THRESHOLD = 0.45


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"[^a-zа-я0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def grams(s, n=8):
    s = norm(s)
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def jac(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def case_text(c):
    """Текст кейса. CASES — кортежи (id, класс, prompt), не словари."""
    if isinstance(c, (tuple, list)):
        return str(c[2]) if len(c) > 2 else " ".join(str(x) for x in c)
    for key in ("prompt", "question", "text", "setup", "body"):
        if c.get(key):
            return str(c[key])
    return json.dumps(c, ensure_ascii=False)


def main():
    cases = probe12.CASES
    print("кейсов пробы: %d" % len(cases))
    rows = []
    for p in CORPORA:
        for f in sorted(glob.glob(os.path.join(p, "*.jsonl"))):
            try:
                fh = open(f, encoding="utf-8")
            except OSError:
                continue
            with fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except Exception:      # noqa: BLE001
                        continue
                    for m in r.get("messages", []):
                        if m.get("role") == "user":
                            rows.append((os.path.basename(os.path.dirname(f))
                                         + "/" + os.path.basename(f),
                                         str(m.get("content"))))
                            break
    print("user-сообщений в корпусах: %d" % len(rows))

    worst = []
    for c in cases:
        cid = c[0] if isinstance(c, (tuple, list)) else (c.get("id") or "?")
        ct = grams(case_text(c))
        best = (0.0, "")
        for src, txt in rows:
            j = jac(ct, grams(txt))
            if j > best[0]:
                best = (j, src + " :: " + norm(txt)[:100])
        worst.append((best[0], cid, best[1]))

    print("\nпо кейсам (максимум совпадения с любым корпусом):")
    for j, cid, where in sorted(worst, reverse=True):
        flag = "  ЗАГРЯЗНЕНИЕ" if j >= THRESHOLD else ""
        print("  %-8s %.2f  %s%s" % (cid, j, where, flag))

    mx = max(w[0] for w in worst)
    print("\nмаксимум: %.2f (порог %.2f)" % (mx, THRESHOLD))
    if mx >= THRESHOLD:
        print("ВЕРДИКТ: кейсы пробы присутствуют в корпусах — оценки пробы завышены")
        return 2
    print("ВЕРДИКТ: проба чиста от корпусов")
    return 0


if __name__ == "__main__":
    sys.exit(main())
