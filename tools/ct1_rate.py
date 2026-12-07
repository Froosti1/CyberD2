#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C-T1: сколько на самом деле стоит эта задача.

Ночной замер через шим записал 2/2, мой повтор — 0/2 при том же коде
подсчёта. Значит двух прогонов недостаточно: вердикт по задаче зависит от
того, попал ли в ответ ожидаемый идентификатор. Здесь набирается выборка
из N прогонов, и результат подаётся как частота, а не как «прошла/не прошла».
"""
import json
import sys

sys.path.insert(0, "/root")
import bench_brain as bb          # noqa: E402
from bench_clean import TASKS      # noqa: E402

bb.OLLAMA = "http://127.0.0.1:11435/api/chat"
N = 8

task = next(t for t in TASKS if t[1] == "C-T1")
cat, tid, prompt, use_tools, checks = task
print("проверки задачи:", checks)
print("прогонов:", N, "\n")

hits = 0
detail = []
for i in range(1, N + 1):
    try:
        data, dt = bb.call("glm-4.7-flash-cyber:latest", prompt, True, n=512)
    except Exception as exc:      # noqa: BLE001
        print(f"{i}: ОШИБКА {exc}")
        continue
    res = bb.score(task, data)
    text = ((data.get("message") or {}).get("content") or "")
    hits += 1 if res["pass"] else 0
    has_req = "req_" in text
    detail.append({"run": i, "pass": res["pass"], "req_": has_req,
                   "failed": res.get("failed") or [], "seconds": round(dt, 1),
                   "len": len(text)})
    print(f"{i}: {'PASS' if res['pass'] else 'FAIL'}"
          f" | 'req_'={has_req} | {round(dt,1)}с | символов={len(text)}")

print(f"\nитог: {hits}/{N} = {round(100.0*hits/N)}%")
json.dump(detail, open("/root/evidence/ct1_rate.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("-> /root/evidence/ct1_rate.json")
