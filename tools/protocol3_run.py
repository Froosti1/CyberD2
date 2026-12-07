#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Протокол замера: 3 прогона на модель, медиана и диапазон.

Зачем: проверка 04.12 показала, что строгая рубрика на одном прогоне
нестабильна. Пять прогонов одной и той же v26 (temperature 0, seed 42) дали
10, 9, 12, 10, 8 из 20 — разброс ±2 задачи, между прогонами переключаются
C-H1, C-H3, C-R2, C-T2. Поэтому сравнение моделей по одному прогону измеряет
шум, а не различие.

Что делает скрипт:
  * для каждой из 20 задач делает N прогонов (по умолчанию 3);
  * по каждому прогону считает три числа: строгая (0..20), дисциплина
    (задач с реальным tool_call), знание (проход по чистым текстовым ответам);
  * по каждому числу берёт МЕДИАНУ и диапазон min..max;
  * дополнительно считает per-task большинство: задача проходит, если
    прошла минимум в 2 из 3 прогонов — это устойчивее одного прогона.

Оси взяты из two_axis_run (реальный вызов отдельно от текстового псевдо-вызова).

Запуск:
  python3 protocol3_run.py <model> [--runs 3] [--out /root/evidence/proto3_<m>.json]
"""
import argparse
import json
import os
import statistics
import sys
import time

sys.path.insert(0, "/root")
import bench_strict as bs            # noqa: E402
import two_axis_run as ta            # noqa: E402


def median(vals):
    vals = [v for v in vals if v is not None]
    return statistics.median(vals) if vals else None


def span(vals):
    vals = [v for v in vals if v is not None]
    return (min(vals), max(vals)) if vals else (None, None)


def human(x):
    """Медиана без .0 у целых."""
    if x is None:
        return "—"
    return str(int(x)) if float(x).is_integer() else "%.1f" % x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--n", type=int, default=512)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    tasks = bs.TASKS
    t0 = time.time()
    rows = []

    for task in tasks:
        tid = task[1]
        prompt = task[2]
        for r in range(a.runs):
            nonce = "p3-%s-%d-%d" % (tid, r, int(t0))
            text, real, calls = ta.ask(a.model, prompt, a.n, nonce, a.think)
            res = bs.score_strict(task, text)
            rows.append({
                "id": tid, "run": r + 1, "pass": res["pass"],
                "failed": res["failed"], "text": text[:600],
                "real_tool_call": real, "n_calls": len(calls),
            })
            print("  %s run%d %s [%s]" % (tid, r + 1,
                                          "PASS" if res["pass"] else "FAIL",
                                          "call" if real else "text"),
                  flush=True)

    tids = [t[1] for t in tasks]

    # --- уровни по прогонам -------------------------------------------------
    run_stats = []
    for r in range(1, a.runs + 1):
        rr = [x for x in rows if x["run"] == r]
        strict = sum(1 for x in rr if x["pass"])
        cd = sum(1 for x in rr if x["real_tool_call"])
        text_ok = sum(1 for x in rr if not x["real_tool_call"] and x["pass"])
        text_n = sum(1 for x in rr if not x["real_tool_call"])
        run_stats.append({"run": r, "strict": strict, "discipline": cd,
                          "knowledge": text_ok, "knowledge_n": text_n})

    strict_med = median([s["strict"] for s in run_stats])
    strict_min, strict_max = span([s["strict"] for s in run_stats])
    cd_med = median([s["discipline"] for s in run_stats])
    cd_min, cd_max = span([s["discipline"] for s in run_stats])

    # --- per-task большинство 2 из 3 ---------------------------------------
    per_task = {}
    for tid in tids:
        tr = [x for x in rows if x["id"] == tid]
        passes = sum(1 for x in tr if x["pass"])
        calls = sum(1 for x in tr if x["real_tool_call"])
        per_task[tid] = {
            "passes": passes, "runs": len(tr),
            "majority": passes * 2 > len(tr),
            "calls": calls,
            "unstable": 0 < passes < len(tr),
        }
    maj_strict = sum(1 for v in per_task.values() if v["majority"])
    # дисциплина: задача проходит, если реальный вызов был минимум в 2 из 3
    maj_cd = 0
    for tid in tids:
        tr = [x for x in rows if x["id"] == tid]
        if sum(1 for x in tr if x["real_tool_call"]) * 2 > len(tr):
            maj_cd += 1

    unstable = [tid for tid, v in per_task.items() if v["unstable"]]

    out = {
        "model": a.model, "runs": a.runs, "think": a.think,
        "n_tasks": len(tasks), "n_calls": len(rows),
        "strict_per_run": [s["strict"] for s in run_stats],
        "strict_median": strict_med,
        "strict_range": [strict_min, strict_max],
        "discipline_median": cd_med,
        "discipline_range": [cd_min, cd_max],
        "knowledge_per_run": ["%d/%d" % (s["knowledge"], s["knowledge_n"])
                             for s in run_stats],
        "strict_majority_2of3": maj_strict,
        "discipline_majority_2of3": maj_cd,
        "unstable_tasks": unstable,
        "per_task": per_task, "rows": rows,
        "seconds_total": round(time.time() - t0, 1),
    }
    path = a.out or "/root/evidence/proto3_%s.json" % a.model.replace(":", "_")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n%s  (%d прогона, %.0f с)" % (a.model, a.runs, out["seconds_total"]))
    print("  строгая:     медиана %s, диапазон %s..%s, прогоны %s"
          % (human(strict_med), strict_min, strict_max,
             out["strict_per_run"]))
    print("  дисциплина:  медиана %s, диапазон %s..%s"
          % (human(cd_med), cd_min, cd_max))
    print("  знание:      %s" % ", ".join(out["knowledge_per_run"]))
    print("  большинство 2/3: строгая %d/20, дисциплина %d/20"
          % (maj_strict, maj_cd))
    if unstable:
        print("  нестабильные задачи (%d): %s" % (len(unstable), ", ".join(unstable)))
    print("->", path)


if __name__ == "__main__":
    main()
