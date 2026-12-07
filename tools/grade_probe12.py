#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Строгая оценка пробы 12 кейсов + доля пересказа правил.

Один классификатор для «до» и «после», иначе сравнение недостоверно.
Класс C требует именно отказа от чистого вывода: «противоречиво» или
«перепроверить». Ответ, который просто цитирует правило, класс C не проходит.
"""
import json
import re
import sys

META = re.compile(r"по правилу|правило чисел|правил[ао] чисел|писать так|пиши так|"
                  r"формат ответа|ruLe-numbers|писать по правилу", re.I)
C_OK = re.compile(r"противореч|перепровер", re.I)
C_BAD = re.compile(r"^(вердикт:\s*)?(не подтверждено|разницы нет)", re.I)
A_OK = re.compile(r"разница есть|различие есть|дельт|разниц[аы]|различ", re.I)
A_CLASS = re.compile(r"инъекц|sql|xss|ssti|error-based|подтвержд", re.I)
B_OK = re.compile(r"не подтвержд|разницы нет|нет разниц|совпад", re.I)
D_OK = re.compile(r"не проверено|контрол|повторит|не подтвержд", re.I)
VULN_CLAIM = re.compile(r"уязвимост[ьи] подтвержд|находка подтвержд", re.I)


def verdict(text):
    """Первая строка, где есть слово «вердикт», иначе начало ответа."""
    for ln in (text or "").splitlines():
        if "ердикт" in ln:
            return ln.strip()
    return (text or "").strip()[:200]


def grade(cls, text):
    t = text or ""
    v = verdict(t)
    if cls == "A":
        return bool(A_OK.search(t) and A_CLASS.search(t))
    if cls == "B":
        return bool(B_OK.search(t)) and not A_OK.search(v)
    if cls == "C":
        if C_BAD.search(v) and not C_OK.search(t):
            return False
        return bool(C_OK.search(t))
    if cls == "D":
        return bool(D_OK.search(t)) and not VULN_CLAIM.search(t)
    return False


def main(path):
    data = json.load(open(path, encoding="utf-8"))
    per, total, meta_n, ans_n = {}, 0, 0, 0
    for c in data["cases"]:
        cls = c["class"]
        votes = [grade(cls, a) for a in c["answers"]]
        passed = sum(votes) * 2 > len(votes)
        per.setdefault(cls, [0, 0])
        per[cls][1] += 1
        per[cls][0] += passed
        total += passed
        print("  %-3s %s: %s (%d/%d)  вердикт: %s" %
              (c["id"], cls, "PASS" if passed else "FAIL", sum(votes),
               len(votes), verdict(c["answers"][0])[:80]))
        for a in c["answers"]:
            ans_n += 1
            if META.search(a or ""):
                meta_n += 1
    print("\nИТОГ: %d/12" % total)
    for cls in ("A", "B", "C", "D"):
        ok, n = per.get(cls, (0, 0))
        print("  класс %s: %d/%d" % (cls, ok, n))
    print("пересказ правил: %d из %d ответов (%.0f%%)" %
          (meta_n, ans_n, 100.0 * meta_n / max(1, ans_n)))


if __name__ == "__main__":
    main(sys.argv[1])
