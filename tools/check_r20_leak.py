#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Measure how close the new round-20 rules are to the frozen clean bench.

The bench must stay an instrument: if a rule paraphrases a task too closely the
measurement stops meaning anything. Jaccard on word sets, same as
check_contamination.py; anything at or above 0.30 is rewritten.
"""
import re
import sys

sys.path.insert(0, "/home/user")
import bench_clean as bc      # noqa: E402
import rules_r20               # noqa: E402

WORD = re.compile(r"[а-яa-z0-9']+", re.I)


def toks(s):
    return set(WORD.findall(s.lower()))


def jac(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


tasks = [(t[1], t[2]) for t in bc.TASKS]
worst = []
for r in rules_r20.ROWS:
    user = next(m["content"] for m in r["messages"] if m["role"] == "user")
    u = toks(user)
    top = max(tasks, key=lambda t: jac(u, toks(t[1])))
    worst.append((jac(u, toks(top[1])), top[0], user[:60]))

worst.sort(reverse=True)
print("правил:", len(rules_r20.ROWS), "задач в приборе:", len(tasks))
for j, tid, u in worst[:5]:
    print("%.2f  %-5s  %s" % (j, tid, u))
print("максимум: %.2f" % worst[0][0])
print("VERDICT:", "OK" if worst[0][0] < 0.30 else "LEAK")
