#!/usr/bin/env python3
"""Quantify the platform-context effect: bench through the shim (11435).

The shim injects AGENTS.md into every request that carries tools, so this run
measures v26 WITH the stand instructions vs the frozen direct-Ollama runs.
Instrument mechanics are identical to bench_clean (same SYS, tasks, scorer).
"""
import json
import os
import sys
import time

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402

bb.OLLAMA = "http://127.0.0.1:11435/api/chat"


def run_all(model, runs=2, n=512):
    rows = []
    t0 = time.time()
    for r in range(1, runs + 1):
        for task in TASKS:
            cat, tid, prompt, use_tools, _checks = task
            data, dt = bb.call(model, prompt, True, n=n)  # always with tools -> AGENTS.md injected
            res = bb.score(task, data)
            res["run"] = r
            res["seconds"] = dt
            rows.append(res)
            print(f"  {tid} run{r} {'PASS' if res['pass'] else 'FAIL'}", flush=True)
    per = {}
    for tid in [t[1] for t in TASKS]:
        tr = [x for x in rows if x["id"] == tid]
        per[tid] = {"passes": sum(1 for x in tr if x["pass"]),
                    "runs": len(tr),
                    "majority": sum(1 for x in tr if x["pass"]) * 2 > len(tr)}
    majority = sum(1 for v in per.values() if v["majority"])
    out = {"model": model, "via": "shim+AGENTS.md", "majority": majority,
           "total": len(TASKS), "points": majority * 5 - (len(TASKS) - majority) * 5,
           "per_task": per, "seconds_total": round(time.time() - t0, 1)}
    path = f"/root/evidence/clean/shim_{model.replace(':', '_').replace('/', '_')}.json"
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n{model} via shim: {majority}/{len(TASKS)} ({out['points']:+d}) -> {path}")
    return out


if __name__ == "__main__":
    model = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-cyber:latest"
    run_all(model)
