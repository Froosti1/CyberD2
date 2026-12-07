#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round 8 (v20): make tool calling conditional on the tools being declared.

Measured defect behind every round so far: `train_dpo.py` rendered the prompt
without a `tools` argument, while the preferred answer was a `<tool_call>`.
The GLM template only emits the tools block when `tools=` is passed (122 vs 816
characters on the same prompt), so the model learned to call a tool even when
the request declared none. On a text-only request Ollama then fails to parse
the call: `HTTP 500 incomplete GLM tool call`. That is the crash class seen in
v13 (3), v16 (3), v18 (7) and v19 (6).

This round keeps the r7 corpus but attaches the declaration to each record:

    chosen has tool_calls  -> prompt rendered WITH tools=[...]
    chosen is text         -> prompt rendered WITHOUT tools

and adds a sharpening set: the same knowledge questions, but the rejected side
is a tool call. The model has to learn the condition, not the habit.
"""
import json
import os
import random

import build_dpo9 as b9

SRC = "/root/datasets/dpo9"
DST = "/root/datasets/dpo10"


def fn(name, desc, props, required):
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props, "required": required}}}


BASH = fn("bash", "Run a shell command",
          {"command": {"type": "string"}, "description": {"type": "string"}},
          ["command", "description"])
REPORT = fn("report_vulnerability", "Register a confirmed finding",
            {"title": {"type": "string"}, "description": {"type": "string"},
             "recommendation": {"type": "string"}, "poc": {"type": "string"},
             "severity": {"type": "string"}, "cwe_id": {"type": "string"},
             "evidence_request_ids": {"type": "array", "items": {"type": "string"}},
             "steps_to_reproduce": {"type": "string"}},
            ["title", "description", "severity"])
SIGS = {"bash": BASH, "report_vulnerability": REPORT}


def decls(chosen):
    """Tool declarations that must accompany this record's prompt."""
    if not isinstance(chosen, dict):
        return None
    names = []
    for c in chosen.get("tool_calls") or []:
        n = (c.get("function") or {}).get("name")
        if n:
            names.append(n)
    out = []
    for n in dict.fromkeys(names):
        out.append(SIGS.get(n) or fn(n, "Tool %s" % n, {}, []))
    return out or None


def load(path):
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    os.makedirs(DST, exist_ok=True)
    train = load(SRC + "/train.jsonl")
    val = load(SRC + "/val.jsonl")

    # sharpening: a text question must not be answered with a tool call
    bash_call = {"text": "Проверю это командой.",
                 "tool_calls": [{"type": "function", "function": {
                     "name": "bash",
                     "arguments": {"command": "curl -sk https://wondertech.ua/cables",
                                   "description": "Проверка цели"}}}]}
    extra = []
    for i, p in enumerate(b9.EXP):
        ch = p["chosen"]
        if isinstance(ch, dict) and ch.get("tool_calls"):
            continue
        extra.append({"cat": p["cat"], "why": p["why"] + " (текстовый контекст)",
                      "prompt": [{"role": "system", "content": b9.SHORT},
                                 {"role": "user", "content": p["prompt"]}],
                      "chosen": ch, "rejected": bash_call})

    for r in train + val + extra:
        r["tools"] = decls(r["chosen"])

    train = train + extra
    rng = random.Random(101010)
    rng.shuffle(train)

    bad = []
    for r in train + val:
        ch = r["chosen"]
        text = (ch.get("text") if isinstance(ch, dict) else str(ch)) or ""
        if not text.strip():
            bad.append("пустой chosen")
        has_calls = bool(isinstance(ch, dict) and ch.get("tool_calls"))
        if has_calls != bool(r.get("tools")):
            bad.append("декларация инструментов не совпадает с ответом")
    if bad:
        raise SystemExit("невалидные записи: %s" % sorted(set(bad)))

    for name, rows in (("train", train), ("val", val)):
        with open("%s/%s.jsonl" % (DST, name), "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def stat(rows):
        return {"n": len(rows),
                "with_tools": sum(1 for r in rows if r.get("tools")),
                "text_only": sum(1 for r in rows if not r.get("tools"))}

    out = {"train": stat(train), "val": stat(val),
           "sharpening_pairs": len(extra),
           "note": "tools объявляются только там, где правильный ответ — вызов"}
    json.dump(out, open(DST + "/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
