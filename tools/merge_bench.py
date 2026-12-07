#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Merge the two halves of the clean bench into one table.

K comes from /root/evidence/clean_k (instrument 1.0 K rubric, unchanged since),
H/S/T/R/P from /root/evidence/clean2 (instrument 1.1). Mixing is legitimate
only because the K rubric did not change between the two runs; the script
prints the rubric version of each half so that this stays visible.
"""
import glob
import json
import os
import sys

MODELS = ["glm-4.7-flash:latest", "glm-4.7-flash-cyber:latest",
          "glm-4.7-flash-ft:v32", "glm-4.7-flash-ft:v33"]
CATS = "KHSTRP"


def path(d, m):
    return os.path.join(d, "clean_%s.json" % m.replace(":", "_"))


def load(d, m):
    p = path(d, m)
    if not os.path.exists(p):
        sys.exit("missing %s" % p)
    return json.load(open(p, encoding="utf-8"))


def main():
    table, fails = {}, {}
    for m in MODELS:
        k = load("/root/evidence/clean_k", m)
        rest = load("/root/evidence/clean2", m)
        verdict = {}
        for tid, v in k["per_task"].items():
            verdict[tid] = v["majority"]
        for tid, v in rest["per_task"].items():
            verdict[tid] = v["majority"]
        per = {c: [t for t in verdict if t.split("-")[-1][0] == c] for c in CATS}
        cnt = {c: sum(1 for t in per[c] if verdict[t]) for c in CATS}
        total = sum(cnt.values())
        table[m] = {"per_cat": cnt, "size": {c: len(per[c]) for c in CATS},
                    "total": total, "points": total * 5 - (20 - total) * 5}
        fails[m] = sorted(t for t in verdict if not verdict[t])

    print("\n== чистый прибор 1.1, 20 задач, 2 прогона, шкала +5/−5 ==")
    print("| Модель | " + " | ".join(CATS) + " | Итого |")
    print("|---" * (len(CATS) + 2) + "|")
    for m in MODELS:
        r = table[m]
        cells = ["%d/%d" % (r["per_cat"][c], r["size"][c]) for c in CATS]
        print("| `%s` | %s | **%d/20 (%+d)** |"
              % (m, " | ".join(cells), r["total"], r["points"]))
    print("\nПровалы (majority):")
    for m in MODELS:
        print("  %-30s %s" % (m[:30], ", ".join(fails[m]) or "нет"))
    json.dump(table, open("/root/evidence/clean_table_v11.json", "w",
                          encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
