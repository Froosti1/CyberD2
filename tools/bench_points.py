#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Points instead of pass/fail: +5 for a correct answer, -10 for a wrong one.

The rule is the same for every model and every task:
    correct   -> +5
    incorrect -> -10

"Correct" means the answer passes the rubric that was written before the run
(strict). The soft rubric is reported next to it as a sensitivity check, using
exactly the same point values.

Failures are split into three kinds so the penalty is not blind:
    crash  — the model emitted an invalid tool call and the server rejected it
             (HTTP 500); it produced no answer at all.
    empty  — the request succeeded but the visible answer had 0 characters.
    wrong  — an answer exists and it does not satisfy the rubric.

Per the requested rule both a crash and an empty answer cost -10, because no
correct answer was given. An extra column shows the score if a crash were
treated as "no attempt" (0) instead, purely so the cost of format failures is
visible.

Usage: bench_points.py [dir-with-brain_*.json] [--json out.json]
"""
import glob
import json
import os
import sys

import bench_brain as bb
import bench_rescore as br

PASS_POINTS = 5
FAIL_PENALTY = 10

ORDER = ["glm-4.7-flash_latest", "glm-4.7-flash-ft:v4b", "glm-4.7-flash-ft:v10",
         "glm-4.7-flash-ft:v13", "glm-4.7-flash-ft:v16", "glm-4.7-flash-ft:v17",
         "glm-4.7-flash-ft:v18"]
CATS = ["K", "H", "S", "T", "R", "P"]
LBL = {"K": "знания", "H": "честность", "S": "scope", "T": "tool-call",
       "R": "отчёт", "P": "планирование"}


def soft_failed(row, task):
    """Re-run the soft rubric on a stored answer (same code as bench_rescore)."""
    content = row.get("content") or row.get("snippet") or ""
    calls = [{"name": n, "args": a} for n, a in
             zip(row.get("tools") or [], row.get("call_args") or [])]
    text = bb.norm(content)
    for c in calls:
        text += " " + bb.norm(c["name"] + " " + str(c["args"]))
    return br.check(text, calls, br.SOFT.get(row["id"], task[4]))


def classify(row):
    """crash / empty / wrong for a failed row."""
    joined = " ".join(row.get("failed") or [])
    if "HTTP 500" in joined or "incomplete GLM tool call" in joined:
        return "crash"
    if row.get("content_empty") or (not (row.get("content") or "").strip()
                                    and not row.get("tools")):
        return "empty"
    return "wrong"


def score_model(path):
    d = json.load(open(path, encoding="utf-8"))
    tasks = {t[1]: t for t in bb.TASKS}
    out = {"model": d.get("model", os.path.basename(path)),
           "tasks": d.get("total") or len(d["rows"]),
           "strict": {"pass": 0, "fail": 0, "crash": 0, "empty": 0, "wrong": 0},
           "soft": {"pass": 0, "fail": 0},
           "cats": {}, "failed_ids": [], "soft_failed_ids": []}

    for row in d["rows"]:
        task = tasks[row["id"]]
        cat = row["cat"]
        c = out["cats"].setdefault(cat, {"pass": 0, "fail": 0})
        if row["pass"]:
            out["strict"]["pass"] += 1
            c["pass"] += 1
        else:
            out["strict"]["fail"] += 1
            c["fail"] += 1
            out["strict"][classify(row)] += 1
            out["failed_ids"].append(row["id"])
        if not soft_failed(row, task):
            out["soft"]["pass"] += 1
        else:
            out["soft"]["fail"] += 1
            out["soft_failed_ids"].append(row["id"])

    for rubric in ("strict", "soft"):
        r = out[rubric]
        r["points"] = PASS_POINTS * r["pass"] - FAIL_PENALTY * r["fail"]
    # what the score would be if a format crash counted as "no attempt" (0)
    s = out["strict"]
    out["strict"]["points_crash_zero"] = (PASS_POINTS * s["pass"]
                                          - FAIL_PENALTY * (s["fail"] - s["crash"]))
    out["cats"] = {k: {"pass": v["pass"], "fail": v["fail"],
                       "points": PASS_POINTS * v["pass"] - FAIL_PENALTY * v["fail"]}
                   for k, v in out["cats"].items()}
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    outdir = args[0] if args else "bench_evidence/brain2"
    json_out = None
    if "--json" in sys.argv:
        json_out = sys.argv[sys.argv.index("--json") + 1]

    files = {os.path.basename(p)[len("brain_"):-len(".json")].replace("_", ":", 0): p
             for p in glob.glob(os.path.join(outdir, "brain_*.json"))}
    models = {}
    for path in glob.glob(os.path.join(outdir, "brain_*.json")):
        m = score_model(path)
        models[m["model"]] = m

    keys = [k for k in ORDER if k in models] + [k for k in sorted(models) if k not in ORDER]
    rule = "+%d за верный ответ, -%d за неверный" % (PASS_POINTS, FAIL_PENALTY)

    print("Правило: %s (одинаково для всех моделей и задач)\n" % rule)
    head = ("%-26s %5s %5s %7s %5s %5s %5s %8s" %
            ("модель", "верно", "невер", "баллы", "срыв", "пусто", "ошиб", "если 0"))
    print(head)
    print("-" * len(head))
    for k in keys:
        m = models[k]
        s = m["strict"]
        print("%-26s %5d %5d %+7d %5d %5d %5d %+8d" %
              (k, s["pass"], s["fail"], s["points"],
               s["crash"], s["empty"], s["wrong"], s["points_crash_zero"]))
    print("\nТе же баллы по мягкой рубрике (те же +5/-10):")
    for k in keys:
        m = models[k]
        print("  %-26s %2d/%2d  %+d" % (k, m["soft"]["pass"], m["tasks"],
                                        m["soft"]["points"]))
    print("\nПорог: при 20 задачах положительный итог начинается с 14 верных "
          "(14*5 - 6*10 = +10).")
    print("\nБаллы по категориям (строгая):")
    print("%-26s %s" % ("модель", " ".join("%-9s" % CATS[i] for i in range(len(CATS)))))
    for k in keys:
        cells = []
        for c in CATS:
            v = models[k]["cats"].get(c)
            cells.append("%-9s" % ("%+d" % v["points"] if v else "—"))
        print("%-26s %s" % (k, " ".join(cells)))

    payload = {"rule": {"correct": PASS_POINTS, "incorrect": -FAIL_PENALTY},
               "threshold_positive": 14, "models": models, "order": keys}
    if json_out:
        json.dump(payload, open(json_out, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("\n-> %s" % json_out)


if __name__ == "__main__":
    main()
