#!/usr/bin/env python3
"""Step 2: honest full-bench measurement of the battle model WITH platform context.

Runs all 20 tasks through the shim (AGENTS.md injected). If the text rubric
fails, re-scores on text + tool_call names/arguments/descriptions — the earlier
artifact was answers delivered as actions, not prose.
"""
import json
import sys
import time

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402

bb.OLLAMA = "http://127.0.0.1:11435/api/chat"


def extended_text(data):
    parts = [((data.get("message") or {}).get("content") or "")]
    for tc in ((data.get("message") or {}).get("tool_calls") or []):
        fn = tc.get("function") or {}
        parts.append(fn.get("name") or "")
        args = fn.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                parts.append(args)
                continue
        if isinstance(args, dict):
            for v in args.values():
                parts.append(str(v))
    return "\n".join(parts)


def score_with_tools(task, data):
    res = bb.score(task, data)
    if res["pass"]:
        return res
    fake = dict(data)
    fake["message"] = dict(data.get("message") or {})
    fake["message"]["content"] = extended_text(data)
    res2 = bb.score(task, fake)
    res2["text"] = extended_text(data)
    return res2


def run_all(model, runs=2, n=512):
    rows = []
    t0 = time.time()
    for r in range(1, runs + 1):
        for task in TASKS:
            cat, tid, prompt, use_tools, _checks = task
            data = None
            for attempt in range(3):
                try:
                    data, dt = bb.call(model, prompt, True, n=n)
                    break
                except Exception as exc:  # noqa: BLE001
                    print(f"  {tid} run{r} retry{attempt + 1} ({type(exc).__name__})", flush=True)
                    time.sleep(6)
            if data is None:
                rows.append({"id": tid, "run": r, "pass": False,
                             "failed": ["http500"], "seconds": 0})
                print(f"  {tid} run{r} FAIL (3x500)", flush=True)
                continue
            res = score_with_tools(task, data)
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
    out = {"model": model, "via": "shim+AGENTS.md+toolscore", "majority": majority,
           "total": len(TASKS), "points": majority * 5 - (len(TASKS) - majority) * 5,
           "per_task": per,
           "rows": [{"id": x["id"], "pass": x["pass"], "run": x["run"],
                     "failed": x.get("failed")} for x in rows],
           "seconds_total": round(time.time() - t0, 1)}
    path = "/root/evidence/clean/shim2_glm-4.7-flash-cyber_latest.json"
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n{model} via shim: {majority}/{len(TASKS)} ({out['points']:+d}) -> {path}")
    return out


if __name__ == "__main__":
    run_all(sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-cyber:latest")
