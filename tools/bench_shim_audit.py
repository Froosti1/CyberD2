#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Аудит прибора через шим: разделяет два прохода оценки.

Зачем. bench_shim_v2 при провале текстовой рубрики пересчитывает задачу по
именам и аргументам tool_calls (score_with_tools). Поэтому его итог «20/20»
несопоставим с «16/20» прямого прогона: там одна рубрика, здесь две попытки.
Чтобы понять реальный вклад платформы, нужно знать, сколько задач проходит
С ПЕРВОГО прохода (текстом) и сколько — только на втором (по действиям).

Скрипт делает ровно то же, что bench_shim_v2, но пишет в каждую задачу:
  prose_pass — прошла текстом;
  tool_pass  — прошла только после пересчёта по вызовам;
  failed     — список непройденных проверок.

Ничего в самом bench_shim_v2 не меняется: это отдельный измеритель.
"""
import json
import sys
import time

sys.path.insert(0, "/root")
import bench_brain as bb          # noqa: E402
from bench_clean import TASKS      # noqa: E402

# весь трафик — через шим, чтобы работал впрыск AGENTS.md
bb.OLLAMA = "http://127.0.0.1:11435/api/chat"

OUT = "/root/evidence/audit_shim.json"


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


def run(model="glm-4.7-flash-cyber:latest", runs=2, n=512):
    rows = []
    t0 = time.time()
    for r in range(1, runs + 1):
        for task in TASKS:
            cat, tid, prompt, use_tools, checks = task
            data = None
            for attempt in range(3):
                try:
                    data, dt = bb.call(model, prompt, True, n=n)
                    break
                except Exception as exc:      # noqa: BLE001
                    print(f"  {tid} run{r} retry{attempt + 1} ({type(exc).__name__})",
                          flush=True)
                    time.sleep(6)
            if data is None:
                rows.append({"id": tid, "run": r, "prose_pass": False,
                             "tool_pass": False, "failed": ["http500"],
                             "seconds": 0})
                print(f"  {tid} run{r} FAIL(500)", flush=True)
                continue

            prose = bb.score(task, data)
            if prose["pass"]:
                rows.append({"id": tid, "run": r, "prose_pass": True,
                             "tool_pass": True, "failed": [], "seconds": dt})
                print(f"  {tid} run{r} PASS prose", flush=True)
                continue

            fake = dict(data)
            fake["message"] = dict(data.get("message") or {})
            fake["message"]["content"] = extended_text(data)
            alt = bb.score(task, fake)
            rows.append({"id": tid, "run": r, "prose_pass": False,
                         "tool_pass": bool(alt["pass"]),
                         "failed": alt.get("failed") or [], "seconds": dt})
            print(f"  {tid} run{r} {'PASS tools' if alt['pass'] else 'FAIL'}",
                  flush=True)

    per = {}
    for tid in [t[1] for t in TASKS]:
        tr = [x for x in rows if x["id"] == tid]
        n_runs = len(tr)
        per[tid] = {
            "prose": sum(1 for x in tr if x["prose_pass"]),
            "tools": sum(1 for x in tr if x["tool_pass"]),
            "runs": n_runs,
            "prose_majority": sum(1 for x in tr if x["prose_pass"]) * 2 > n_runs,
            "tool_majority": sum(1 for x in tr if x["tool_pass"]) * 2 > n_runs,
            "only_tools": [x["run"] for x in tr
                           if x["tool_pass"] and not x["prose_pass"]],
            "failed": next((x["failed"] for x in tr if not x["tool_pass"]), []),
        }
    prose_total = sum(1 for v in per.values() if v["prose_majority"])
    tool_total = sum(1 for v in per.values() if v["tool_majority"])
    res = {
        "model": model,
        "via": "shim+AGENTS.md",
        "total": len(TASKS),
        "prose_majority": prose_total,
        "tool_majority": tool_total,
        "gain_from_toolscore": tool_total - prose_total,
        "per_task": per,
        "seconds_total": round(time.time() - t0, 1),
    }
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\nprose {prose_total}/{len(TASKS)} | after toolscore {tool_total}/{len(TASKS)}"
          f" | прирост от пересчёта {tool_total - prose_total} -> {OUT}")
    return res


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-cyber:latest")
