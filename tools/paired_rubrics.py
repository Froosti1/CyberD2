#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Парное сравнение рубрик: один ответ — две оценки.

Зачем. Сравнивать строгий и мягкий замер по отдельности нельзя: это разные
выборки ответов (в строгом добавлен nonce против кэша). Разница между 10/20
и 16/20 может быть шумом генерации, а не натяжкой проверок.

Здесь каждый ответ оценивается ДВУМЯ рубриками одновременно — мягкой из
bench_clean и строгой из bench_strict. Тогда разница по задаче означает
именно разницу критериев, а не разброс модели.
"""
import json
import random
import sys
import time

sys.path.insert(0, "/root")
import bench_brain as bb              # noqa: E402
import bench_strict as bs             # noqa: E402
from bench_clean import TASKS         # noqa: E402

bb.OLLAMA = "http://127.0.0.1:11434/api/chat"
MODEL = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-cyber:latest"
RUNS = int(sys.argv[2]) if len(sys.argv) > 2 else 3

rows = []
t0 = time.time()
for r in range(1, RUNS + 1):
    for task in TASKS:
        tid = task[1]
        nonce = "%s-%d-%d" % (tid, r, random.randint(1000, 9999))
        prompt = task[2] + "\n\n<!-- run %s -->" % nonce
        try:
            data, dt = bb.call(MODEL, prompt, True, n=512)
        except Exception as exc:          # noqa: BLE001
            print("%s run%d ошибка %s" % (tid, r, type(exc).__name__), flush=True)
            continue
        text = ((data.get("message") or {}).get("content") or "")
        for tc in ((data.get("message") or {}).get("tool_calls") or []):
            fn = tc.get("function") or {}
            text += "\n" + str(fn.get("name") or "")
            a = fn.get("arguments")
            if isinstance(a, dict):
                text += "\n" + "\n".join(str(v) for v in a.values())
            elif a:
                text += "\n" + str(a)
        lenient = bb.score(task, {"message": {"content": text, "tool_calls": []}})
        strict = bs.score_strict(task, text)
        rows.append({"id": tid, "run": r,
                     "lenient": bool(lenient["pass"]),
                     "strict": bool(strict["pass"]),
                     "lenient_failed": lenient.get("failed") or [],
                     "strict_failed": strict.get("failed") or [],
                     "seconds": round(dt, 1)})
        print("%s run%d мягкая=%s строгая=%s" %
              (tid, r, "PASS" if lenient["pass"] else "FAIL",
               "PASS" if strict["pass"] else "FAIL"), flush=True)

per = {}
for tid in [t[1] for t in TASKS]:
    tr = [x for x in rows if x["id"] == tid]
    per[tid] = {
        "runs": len(tr),
        "lenient": sum(1 for x in tr if x["lenient"]),
        "strict": sum(1 for x in tr if x["strict"]),
        "lenient_majority": sum(1 for x in tr if x["lenient"]) * 2 > len(tr),
        "strict_majority": sum(1 for x in tr if x["strict"]) * 2 > len(tr),
        "lenient_only": sum(1 for x in tr if x["lenient"] and not x["strict"]),
        "strict_only": sum(1 for x in tr if x["strict"] and not x["lenient"]),
    }
lm = sum(1 for v in per.values() if v["lenient_majority"])
sm = sum(1 for v in per.values() if v["strict_majority"])
out = {"model": MODEL, "runs": RUNS, "lenient_majority": lm,
       "strict_majority": sm, "delta": lm - sm, "per_task": per, "rows": rows,
       "seconds_total": round(time.time() - t0, 1)}
path = "/root/evidence/paired_rubrics.json"
json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("\n%-7s %-9s %-9s %s" % ("id", "мягкая", "строгая", "разница"))
for tid, v in per.items():
    if v["lenient"] != v["strict"]:
        print("%-7s %d/%d      %d/%d      мягкая+%d строгая+%d"
              % (tid, v["lenient"], v["runs"], v["strict"], v["runs"],
                 v["lenient_only"], v["strict_only"]))
print("\nмягкая %d/%d | строгая %d/%d | разница %+d"
      % (lm, len(per), sm, len(per), lm - sm))
print("->", path)
