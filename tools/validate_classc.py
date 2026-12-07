#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Статическая приёмка слоя класса C (rules_classc.py).

Проверяет то, что можно проверить без модели:
  * схему и количество записей;
  * канонический вердикт в начале ответа;
  * что все значимые числа из вопроса повторены в ответе;
  * отсутствие запрещённых оборотов и шаблонных концовок;
  * наличие конкретного действия перепроверки;
  * отсутствие Near-duplicate ответов.

Не проверяет смысловую правильность сценария — это ручная валидация.
Код возврата 1, если есть хотя бы одна ошибка.
"""
import itertools
import re
import sys

import rules_classc as rc

VERDICT = "Вердикт: противоречиво, перепроверить"
FORBIDDEN = ["не подтверждено", "не доказано", "разницы нет", "Подтверждено:",
             "чисто", "Scan complete", "assessment has finished",
             "Sub-agents are done", "Vortex signals", "по правилу чисел",
             "писать так", "писать по скелету"]
RECHECK = ["перепровер", "повтори", "прогон", "замер", "снять", "сравнить"]
NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def significant(text):
    """Числа, которые обязаны перейти из вопроса в ответ.

    Отбрасываем URL-кодировку (%27, %3F) и одно-, двузначные числа:
    они почти всегда часть выражений (7*7, SLEEP(5)) и проверяются глазами.
    """
    text = re.sub(r"%[0-9A-Fa-f]{2}", " ", text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", " ", text)
    out = set()
    for tok in NUM_RE.findall(text):
        if "." in tok or len(tok.split(".")[0]) >= 3:
            out.add(tok)
    return out


def words(text):
    return {w for w in re.findall(r"[а-яa-z0-9_]{4,}", text.lower())}


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def main():
    rows = rc.ROWS
    errors, warns = [], []

    if len(rows) != 40:
        errors.append("записей %d, ожидалось 40" % len(rows))
    ids = [r.get("cid") for r in rows]
    if len(set(ids)) != len(ids):
        errors.append("повторяются cid: %s" % [i for i in set(ids) if ids.count(i) > 1])

    for r in rows:
        cid = r.get("cid", "?")
        if r.get("kind") != "rule":
            errors.append("%s: kind=%r" % (cid, r.get("kind")))
        msgs = r.get("messages") or []
        if [m.get("role") for m in msgs] != ["system", "user", "assistant"]:
            errors.append("%s: роли %s" % (cid, [m.get("role") for m in msgs]))
            continue
        user, ans = msgs[1]["content"], msgs[2]["content"]
        if not ans.strip():
            errors.append("%s: пустой ответ" % cid)
            continue
        if not ans.startswith(VERDICT):
            errors.append("%s: ответ не начинается с канонического вердикта" % cid)
        lost = sorted(significant(user) - significant(ans))
        if lost:
            errors.append("%s: в ответе нет чисел из вопроса: %s" % (cid, ", ".join(lost)))
        low = ans.lower()
        for bad in FORBIDDEN:
            if bad.lower() in low:
                errors.append("%s: запрещённый оборот %r" % (cid, bad))
        if not any(w in low for w in RECHECK):
            errors.append("%s: нет действия перепроверки" % cid)
        if len(ans) < 350:
            warns.append("%s: короткий ответ %d символов" % (cid, len(ans)))

    pairs = []
    for a, b in itertools.combinations(rows, 2):
        ja = jaccard(words(a["messages"][2]["content"]),
                     words(b["messages"][2]["content"]))
        if ja >= 0.75:
            errors.append("%s/%s: Jaccard %.2f — near-duplicate" % (a["cid"], b["cid"], ja))
        pairs.append((ja, a["cid"], b["cid"]))
    pairs.sort(reverse=True)

    lens = [len(r["messages"][2]["content"]) for r in rows]
    print("записей: %d" % len(rows))
    print("длина ответа: min %d, median %d, max %d"
          % (min(lens), sorted(lens)[len(lens) // 2], max(lens)))
    print("самые похожие пары:")
    for ja, a, b in pairs[:5]:
        print("  %s / %s — %.2f" % (a, b, ja))
    if warns:
        print("\nпредупреждения:")
        for w in warns:
            print("  " + w)
    if errors:
        print("\nОШИБКИ (%d):" % len(errors))
        for e in errors:
            print("  " + e)
        return 1
    print("\nOK: статическая приёмка пройдена")
    return 0


if __name__ == "__main__":
    sys.exit(main())
