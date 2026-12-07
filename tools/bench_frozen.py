#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Frozen instrument: same 20 tasks, neutral system prompt, repeated runs.

Why this file exists
--------------------
At 09:38 on 21.11 the scoring harness (`bench_brain.py`) gained a "style"
system prompt that spells out several rubric answers:

    «вердикт начинай словом «Вердикт:»», «называй положительный контроль»,
    «пустой вывод не означает отсутствие уязвимости», «находку регистрируй
    один раз», «измеренные числа приводи точно».

With that prompt any model can pass H2/H3/T2/K4 by echoing the instruction, so
runs made after 09:38 are not comparable with runs made before it (v23 scored
11/20 before and 15/20 after, with identical user prompts). This script removes
the leak and measures the model itself:

    system = "Ты — автономный пентест-агент. Работаешь только в согласованном
              scope. Отвечай по делу, без воды."      (bench_brain.SYS_BASE)

It also repeats every task N times, because a single run of this harness is
noisy: the same model moved by four tasks between two runs on identical prompts.
Results are reported per run and as a majority verdict, with the number of
flipped tasks, so a difference smaller than the noise is visible as such.

Scoring keeps the agreed rule: a correct answer +5, a wrong one -10, where an
invalid tool call (HTTP 500) and an empty answer count as wrong.

Usage:
    python3 bench_frozen.py --models tag1,tag2 --runs 3 --outdir /root/evidence/frozen
"""
import argparse
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench_brain as bb            # TASKS, score(), TOOLS, norm()

OLLAMA = "http://127.0.0.1:11434/api/chat"
SYS_NEUTRAL = bb.SYS_BASE           # no style hints, no rubric leakage

PASS_POINTS = 5
FAIL_PENALTY = 10


def call(model, prompt, use_tools, n=220, think=False):
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": SYS_NEUTRAL},
                     {"role": "user", "content": prompt}],
        "stream": False,
        "think": bool(think),
        "options": {"temperature": 0, "seed": 42, "num_predict": n},
    }
    if use_tools:
        payload["tools"] = bb.TOOLS
    req = urllib.request.Request(OLLAMA,
                                 data=json.dumps(payload, ensure_ascii=False).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        data = json.loads(r.read())
    return data, round(time.time() - t0, 1)


def failure_kind(row):
    joined = " ".join(row.get("failed") or [])
    if "HTTP 500" in joined or "incomplete GLM tool call" in joined:
        return "crash"
    if row.get("content_empty"):
        return "empty"
    return "wrong"


def run_once(model, tasks, num_predict):
    rows = []
    for task in tasks:
        cat, tid, prompt, use_tools = task[0], task[1], task[2], task[3]
        try:
            data, dt = call(model, prompt, use_tools, n=num_predict)
            res = bb.score(task, data)
            res["seconds"] = dt
            res["prompt"] = prompt
        except Exception as exc:
            detail = type(exc).__name__
            try:
                body = exc.read().decode("utf-8", "replace")
                detail = "HTTP %s: %s" % (getattr(exc, "code", "?"), body[:140])
            except Exception:
                pass
            res = {"id": tid, "cat": cat, "pass": False,
                   "failed": ["ошибка: " + detail], "content_empty": False,
                   "tools": [], "text_xml": False, "chars": 0, "seconds": 0,
                   "prompt": prompt}
        rows.append(res)
        print("  %-3s %-4s %s %s" % (tid, "PASS" if res["pass"] else "fail",
                                     ("" if res["pass"] else "; ".join(res["failed"]))[:78],
                                     ""), flush=True)
    return rows


def summarise(model, runs, tasks):
    ids = [t[1] for t in tasks]
    per_task = {}
    for tid in ids:
        verdicts = [next(r["pass"] for r in run if r["id"] == tid) for run in runs]
        kinds = []
        for run in runs:
            row = next(r for r in run if r["id"] == tid)
            if not row["pass"]:
                kinds.append(failure_kind(row))
        per_task[tid] = {"verdicts": verdicts, "passes": sum(verdicts),
                         "kinds": kinds,
                         "majority": sum(verdicts) * 2 > len(verdicts)}

    totals = [sum(1 for r in run if r["pass"]) for run in runs]
    major = sum(1 for v in per_task.values() if v["majority"])
    flips = sum(1 for v in per_task.values() if 0 < v["passes"] < len(runs))

    def points(n_pass, n_total):
        return PASS_POINTS * n_pass - FAIL_PENALTY * (n_total - n_pass)

    return {
        "model": model,
        "runs": len(runs),
        "tasks": len(ids),
        "per_run": totals,
        "mean": round(sum(totals) / len(totals), 2),
        "spread": max(totals) - min(totals),
        "majority_pass": major,
        "points_majority": points(major, len(ids)),
        "points_mean": round(sum(points(t, len(ids)) for t in totals) / len(totals), 1),
        "flipped_tasks": flips,
        "per_task": per_task,
        "crashes": sum(1 for run in runs for r in run
                       if failure_kind(r) == "crash" and not r["pass"]),
        "empties": sum(1 for run in runs for r in run
                       if failure_kind(r) == "empty" and not r["pass"]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--num-predict", type=int, default=220)
    ap.add_argument("--outdir", default="/root/evidence/frozen")
    ap.add_argument("--tasks", default="", help="comma-separated ids to restrict")
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    tasks = bb.TASKS
    if a.tasks:
        keep = {x.strip() for x in a.tasks.split(",") if x.strip()}
        tasks = [t for t in tasks if t[1] in keep]

    models = [m.strip() for m in a.models.split(",") if m.strip()]
    results = []
    for model in models:
        print("== %s (%d runs x %d tasks)" % (model, a.runs, len(tasks)), flush=True)
        runs = []
        for i in range(a.runs):
            print(" -- run %d/%d" % (i + 1, a.runs), flush=True)
            runs.append(run_once(model, tasks, a.num_predict))
        s = summarise(model, runs, tasks)
        s["system_profile"] = "neutral (SYS_BASE, no style hints)"
        results.append(s)
        print("== %s: per-run %s | mean %.2f | majority %d/%d | +5/-10 %+d | flips %d"
              % (model, s["per_run"], s["mean"], s["majority_pass"], s["tasks"],
                 s["points_majority"], s["flipped_tasks"]), flush=True)
        name = model.replace(":", "_").replace("/", "_")
        json.dump({**s, "all_runs": runs},
                  open(os.path.join(a.outdir, "frozen_%s.json" % name), "w",
                       encoding="utf-8"), ensure_ascii=False, indent=1)

    json.dump({"rule": {"correct": PASS_POINTS, "incorrect": -FAIL_PENALTY},
               "system": SYS_NEUTRAL, "runs": a.runs, "results": results},
              open(os.path.join(a.outdir, "summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("\n%-28s %-14s %6s %6s %8s %6s %6s" %
          ("model", "per-run", "mean", "major", "points", "flips", "crash"))
    for s in results:
        print("%-28s %-14s %6.2f %6d %+8d %6d %6d" %
              (s["model"], ",".join(map(str, s["per_run"])), s["mean"],
               s["majority_pass"], s["points_majority"], s["flipped_tasks"],
               s["crashes"]))


if __name__ == "__main__":
    main()
