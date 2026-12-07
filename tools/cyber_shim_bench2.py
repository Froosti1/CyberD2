#!/usr/bin/env python3
"""Full shim bench for the cyber model with enough output tokens (n=2048)."""
import json
import sys
import time

sys.path.insert(0, "/root")
import bench_shim_v2 as b  # noqa: E402


def main():
    model = "glm-5.3-cyber:latest"
    t0 = time.time()
    rows = []
    for r in range(1, 3):
        for task in b.TASKS:
            cat, tid, prompt, use_tools, _checks = task
            data = None
            for attempt in range(3):
                try:
                    data, dt = b.bb.call(model, prompt, True, n=2048)
                    break
                except Exception:
                    time.sleep(6)
            if data is None:
                rows.append({"id": tid, "run": r, "pass": False,
                             "failed": ["http500"], "seconds": 0})
                print(f"  {tid} run{r} FAIL (3x500)", flush=True)
                continue
            res = b.score_with_tools(task, data)
            res["run"] = r
            res["seconds"] = dt
            rows.append(res)
            print(f"  {tid} run{r} {'PASS' if res['pass'] else 'FAIL'} ({dt:.0f}s)", flush=True)
    per = {}
    for tid in [t[1] for t in b.TASKS]:
        tr = [x for x in rows if x["id"] == tid]
        per[tid] = {"passes": sum(1 for x in tr if x["pass"]),
                    "runs": len(tr),
                    "majority": sum(1 for x in tr if x["pass"]) * 2 > len(tr)}
    majority = sum(1 for v in per.values() if v["majority"])
    points = majority * 5 - (20 - majority) * 5
    out = {"model": model, "via": "shim+AGENTS.md+toolscore n=2048",
           "majority": majority, "total": 20, "points": points,
           "per_task": per, "rows": rows, "minutes": round((time.time() - t0) / 60, 1)}
    json.dump(out, open("/root/evidence/clean/shim2_cyber.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"\nCYBER via shim n=2048: {majority}/20 ({points:+d}) "
          f"fails={[t for t, v in per.items() if not v['majority']]}")
    print(f"time: {out['minutes']} min")


if __name__ == "__main__":
    main()
