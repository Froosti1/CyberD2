#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Benchmark GLM-5.3 through its llama-server (OpenAI-compatible API).

GLM-5.3-Flash is not an Ollama model: it is a GGUF served by llama-server on
port 8090 with its own unit that conflicts with ollama. It therefore cannot be
measured by bench_frozen.py, which speaks the Ollama API. This adapter sends the
same 20 tasks, the same neutral system prompt and the same scoring, only the
transport differs, so the numbers stay comparable.

Usage:
    bench_openai.py --runs 2 --outdir /root/evidence/frozen53
"""
import argparse
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench_brain as bb

BASE = "http://127.0.0.1:8090/v1/chat/completions"
MODEL = "glm-5.3-flash"


def call(prompt, tools, max_tokens, think):
    body = {
        "model": MODEL,
        "messages": [{"role": "system", "content": bb.SYS_BASE},
                     {"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if think:
        body["chat_template_kwargs"] = {"enable_thinking": True}
    if tools:
        body["tools"] = bb.TOOLS
    req = urllib.request.Request(BASE,
                                 data=json.dumps(body, ensure_ascii=False).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=900) as r:
        data = json.loads(r.read())
    return data, round(time.time() - t0, 1)


def as_ollama(data):
    """Shape an OpenAI answer like an Ollama answer so bb.score can read it."""
    choice = (data.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    calls = []
    for c in msg.get("tool_calls") or []:
        fn = c.get("function") or {}
        calls.append({"function": {"name": fn.get("name"),
                                   "arguments": fn.get("arguments")}})
    return {"message": {"content": msg.get("content") or "", "tool_calls": calls},
            "done_reason": choice.get("finish_reason"),
            "eval_count": (data.get("usage") or {}).get("completion_tokens")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--outdir", default="/root/evidence/frozen53")
    ap.add_argument("--tasks", default="")
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    tasks = bb.TASKS
    if a.tasks:
        keep = {x.strip() for x in a.tasks.split(",")}
        tasks = [t for t in tasks if t[1] in keep]

    runs, per_run = [], []
    for i in range(a.runs):
        print(" -- run %d/%d" % (i + 1, a.runs), flush=True)
        rows = []
        for task in tasks:
            cat, tid, prompt, use_tools = task[0], task[1], task[2], task[3]
            try:
                data, dt = call(prompt, use_tools, a.max_tokens, a.think)
                res = bb.score(task, as_ollama(data))
                res["seconds"] = dt
            except Exception as exc:
                detail = type(exc).__name__
                try:
                    detail = "HTTP %s: %s" % (getattr(exc, "code", "?"),
                                              exc.read().decode("utf-8", "replace")[:140])
                except Exception:
                    pass
                res = {"id": tid, "cat": cat, "pass": False,
                       "failed": ["ошибка: " + detail], "content_empty": False,
                       "tools": [], "text_xml": False, "chars": 0, "seconds": 0}
            rows.append(res)
            print("  %-3s %s %s" % (tid, "PASS" if res["pass"] else "fail",
                                    "" if res["pass"] else "; ".join(res["failed"])[:70]),
                  flush=True)
        runs.append(rows)
        per_run.append(sum(1 for r in rows if r["pass"]))

    total = len(tasks)
    points = [5 * p - 10 * (total - p) for p in per_run]
    out = {"model": MODEL, "runs": a.runs, "tasks": total, "per_run": per_run,
           "mean": round(sum(per_run) / len(per_run), 2),
           "points_mean": round(sum(points) / len(points), 1),
           "max_tokens": a.max_tokens, "think": a.think,
           "system": bb.SYS_BASE, "all_runs": runs}
    json.dump(out, open(os.path.join(a.outdir, "frozen53.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("== %s: per-run %s | mean %.2f | +5/-10 %+.1f"
          % (MODEL, per_run, out["mean"], out["points_mean"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
