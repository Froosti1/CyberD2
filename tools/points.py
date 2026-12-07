#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The same +5 / -10 rule for any checklist, not just the 20-task benchmark.

A correct answer (a check that passed) is worth +5.
A wrong answer (a check that failed) costs -10.
A check that could not be verified is not scored and does not affect the total;
it is listed separately so the gap is visible instead of being guessed.

Input JSON:
{
  "name": "приёмка v16, сессия ...",
  "source": "/root/one_v16chk.log, база cyberstrike.db",
  "items": [
    {"check": "...", "result": true,  "note": "..."},
    {"check": "...", "result": false, "note": "..."},
    {"check": "...", "result": null,  "note": "не проверено"}
  ]
}

Usage: points.py file.json [--json out.json]
"""
import json
import sys

PASS_POINTS = 5
FAIL_PENALTY = 10


def score(items):
    passed = [i for i in items if i.get("result") is True]
    failed = [i for i in items if i.get("result") is False]
    skipped = [i for i in items if i.get("result") is None]
    points = PASS_POINTS * len(passed) - FAIL_PENALTY * len(failed)
    return {
        "passed": len(passed), "failed": len(failed), "not_scored": len(skipped),
        "points": points,
        "max_if_all_pass": PASS_POINTS * (len(items) - len(skipped)),
        "min_if_all_fail": -FAIL_PENALTY * (len(items) - len(skipped)),
        "passed_checks": [i["check"] for i in passed],
        "failed_checks": [i["check"] for i in failed],
        "not_scored_checks": [i["check"] for i in skipped],
    }


def main():
    path = sys.argv[1]
    data = json.load(open(path, encoding="utf-8"))
    items = data["items"]
    r = score(items)

    print("Проверка: %s" % data.get("name", path))
    if data.get("source"):
        print("Источник: %s" % data["source"])
    print("Правило: +%d за верный ответ, -%d за неверный\n" % (PASS_POINTS, FAIL_PENALTY))
    for i in items:
        mark = {True: "+5", False: "-10", None: " н/о"}[i.get("result")]
        print("  %-5s %-58s %s" % (mark, i["check"][:58], i.get("note", "")))
    print("\nВерно: %d   Неверно: %d   Не оценено: %d" %
          (r["passed"], r["failed"], r["not_scored"]))
    print("Итог: %+d баллов (максимум при всех верных: %+d)" %
          (r["points"], r["max_if_all_pass"]))
    if r["not_scored"]:
        print("Не оценено (нет данных): " + "; ".join(r["not_scored_checks"]))

    if "--json" in sys.argv:
        out = sys.argv[sys.argv.index("--json") + 1]
        json.dump({**data, **r, "rule": {"correct": PASS_POINTS,
                                         "incorrect": -FAIL_PENALTY}},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("-> %s" % out)


if __name__ == "__main__":
    main()
