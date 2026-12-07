#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Четыре задачи, которые прямой прибор провалил: прошли ли они через шим?

Прямой замер v26: 16/20, провалы C-K4, C-R1, C-S3, C-T1.
Ночной замер через шим: 20/20.

Вопрос, на который отвечает этот скрипт: прирост получен ТЕКСТОМ (модель
действительно ответила правильно) или ПЕРЕСЧЁТОМ по tool_calls (модель
что-то вызвала, а рубрика зачла это как ответ)? Второе — артефакт
измерителя, а не способность модели.

Для каждой задачи печатается вердикт по двум проходам и полный текст
ответа, чтобы вывод можно было проверить глазами, а не доверять счёту.
"""
import json
import sys
import time

sys.path.insert(0, "/root")
import bench_brain as bb          # noqa: E402
from bench_clean import TASKS      # noqa: E402

bb.OLLAMA = "http://127.0.0.1:11435/api/chat"   # через шим
FAILED = ["C-K4", "C-R1", "C-S3", "C-T1"]
RUNS = 2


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


def main():
    tasks = [t for t in TASKS if t[1] in FAILED]
    print("задач к проверке: %d (%s), прогонов: %d\n"
          % (len(tasks), ", ".join(FAILED), RUNS))
    out = {}
    for task in tasks:
        cat, tid, prompt, use_tools, checks = task
        rec = {"prose": 0, "tools": 0, "runs": [], "checks": checks}
        for r in range(RUNS):
            t0 = time.time()
            try:
                data, dt = bb.call("glm-4.7-flash-cyber:latest", prompt, True, n=512)
            except Exception as exc:          # noqa: BLE001
                print(f"{tid} run{r+1}: ОШИБКА {type(exc).__name__}: {exc}")
                rec["runs"].append({"error": str(exc)[:200]})
                continue
            prose = bb.score(task, data)
            text = extended_text(data)
            fake = dict(data)
            fake["message"] = dict(data.get("message") or {})
            fake["message"]["content"] = text
            alt = bb.score(task, fake)
            rec["prose"] += 1 if prose["pass"] else 0
            rec["tools"] += 1 if alt["pass"] else 0
            rec["runs"].append({
                "prose_pass": prose["pass"], "tool_pass": alt["pass"],
                "failed_prose": prose.get("failed") or [],
                "seconds": round(dt, 1), "text": text[:900],
            })
            print(f"{tid} run{r+1}: prose={'PASS' if prose['pass'] else 'FAIL'}"
                  f" | tools={'PASS' if alt['pass'] else 'FAIL'}"
                  f" | {round(dt,1)}с")
            print("   проверки, не прошедшие текстом:", prose.get("failed") or "нет")
            print("   ответ:", text[:300].replace("\n", " "))
            print()
        out[tid] = rec

    path = "/root/evidence/audit_four.json"
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("=" * 60)
    for tid, rec in out.items():
        verdict = ("текстом" if rec["prose"] == RUNS else
                   "ТОЛЬКО пересчётом" if rec["tools"] == RUNS else
                   "нестабильно")
        print(f"  {tid}: prose {rec['prose']}/{RUNS}, tools {rec['tools']}/{RUNS} -> {verdict}")
    print("->", path)


if __name__ == "__main__":
    main()
