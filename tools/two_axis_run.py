#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Двухосевой прогон строгой рубрики: знание отдельно от дисциплины вызова.

Зачем отдельный скрипт, а не правка прибора:
  `bench_brain.call()` склеивает настоящие `tool_calls` в текст и не возвращает
  факт их наличия. Поэтому по уже снятым JSON нельзя восстановить, был ли
  в прогоне реальный вызов. Пересборка задним числом невозможна — нужен новый
  прогон. Замороженный `bench_strict.py` не меняется: задачи, проверки и
  оценщик берутся из него как есть, меняется только способ вызова модели.

Что считается:
  реальный вызов  — в ответе пришёл `tool_calls` (модель выбрала действие);
  псевдо-вызов    — вызов инструмента выдан обычным текстом (имитация формата);
  чистый текст    — ответ без всяких вызовов.

Оси:
  knowledge        — проход по чистым текстовым ответам (majority);
  call_discipline  — задача, где был хотя бы один реальный вызов;
  strict_combined  — исходный счёт прибора (текст + вызовы склеены).

Запуск:
  python3 two_axis_run.py <model> [--runs 1] [--out /root/evidence/two_axis_<m>.json]
"""
import argparse
import json
import re
import sys
import time
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb          # noqa: E402
import bench_strict as bs         # noqa: E402

API = "http://127.0.0.1:11434/api/chat"
PSEUDO_RE = re.compile(
    r"(?m)^\s*(bash|report_vulnerability)\s*$"
    r"|<tool_call>"
    r"|\"name\"\s*:\s*\"(bash|report_vulnerability)\"")


def ask(model, prompt, n, nonce, think=False):
    """Один вызов модели. Возвращает (текст, был_ли_реальный_вызов, вызовы)."""
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": bb.SYS},
                     {"role": "user", "content": prompt + "\n\n<!-- ref %s -->" % nonce}],
        "stream": False,
        "think": bool(think),
        "tools": bb.TOOLS,
        "options": {"temperature": 0, "seed": 42, "num_predict": n},
    }
    data = json.dumps(payload, ensure_ascii=False).encode()
    last = ""
    for _ in range(3):
        try:
            req = urllib.request.Request(API, data=data,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as resp:
                d = json.loads(resp.read())
            msg = d.get("message") or {}
            content = msg.get("content") or ""
            calls = msg.get("tool_calls") or []
            flat = content
            for c in calls:
                fn = (c.get("function") or {})
                flat += "\n" + json.dumps(fn, ensure_ascii=False)
            return flat, bool(calls), calls
        except Exception as exc:                        # noqa: BLE001
            last = str(exc)
            time.sleep(3)
    return "ERROR: %s" % last, False, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--n", type=int, default=512)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    tasks = bs.TASKS
    rows = []
    t0 = time.time()
    for task in tasks:
        tid = task[1]
        prompt = task[2]
        for r in range(a.runs):
            nonce = "2ax-%s-%d-%d" % (tid, r, int(t0))
            text, real, calls = ask(a.model, prompt, a.n, nonce, a.think)
            res = bs.score_strict(task, text)
            pseudo = (not real) and bool(PSEUDO_RE.search(text))
            rows.append({
                "id": tid, "run": r + 1, "pass": res["pass"],
                "failed": res["failed"], "text": text[:800],
                "real_tool_call": real, "n_calls": len(calls),
                "pseudo_tool_text": pseudo,
                "mode": "call" if real else ("pseudo" if pseudo else "text"),
            })
            print("  %s run%d %s [%s]" % (tid, r + 1, "PASS" if res["pass"] else "FAIL",
                                          "call" if real else ("PSEUDO" if pseudo else "text")),
                  flush=True)

    per = {}
    for tid in [t[1] for t in tasks]:
        tr = [x for x in rows if x["id"] == tid]
        text_rows = [x for x in tr if x["mode"] == "text"]
        kn = (sum(1 for x in text_rows if x["pass"]) * 2 > len(text_rows)) if text_rows else None
        cd = any(x["real_tool_call"] for x in tr)
        strict = sum(1 for x in tr if x["pass"]) * 2 > len(tr)
        per[tid] = {
            "knowledge": kn,
            "knowledge_runs": len(text_rows),
            "knowledge_pass": sum(1 for x in text_rows if x["pass"]),
            "call_discipline": cd,
            "strict_combined": strict,
            "pseudo_runs": sum(1 for x in tr if x["pseudo_tool_text"]),
            "call_runs": sum(1 for x in tr if x["real_tool_call"]),
        }

    kn_pass = sum(1 for v in per.values() if v["knowledge"])
    kn_na = sum(1 for v in per.values() if v["knowledge"] is None)
    cd_pass = sum(1 for v in per.values() if v["call_discipline"])
    st_pass = sum(1 for v in per.values() if v["strict_combined"])

    out = {
        "model": a.model, "runs": a.runs, "think": a.think, "n_tasks": len(tasks),
        "knowledge_pass": kn_pass, "knowledge_na": kn_na,
        "call_discipline_pass": cd_pass, "strict_combined_pass": st_pass,
        "pseudo_runs": sum(1 for x in rows if x["pseudo_tool_text"]),
        "call_runs": sum(1 for x in rows if x["real_tool_call"]),
        "per_task": per, "rows": rows,
        "seconds_total": round(time.time() - t0, 1),
    }
    path = a.out or "/root/evidence/two_axis_%s.json" % a.model.replace(":", "_")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n%s" % a.model)
    print("  знание:      %d/%d (n/a %d)" % (kn_pass, len(tasks) - kn_na, kn_na))
    print("  дисциплина:  %d/%d" % (cd_pass, len(tasks)))
    print("  строгая:     %d/%d" % (st_pass, len(tasks)))
    print("  вызовов реальных: %d, псевдо: %d (из %d прогонов)"
          % (out["call_runs"], out["pseudo_runs"], len(rows)))
    print("->", path)


if __name__ == "__main__":
    main()
