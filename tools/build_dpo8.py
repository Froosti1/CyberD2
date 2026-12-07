#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DPO round 8: a gentle nudge instead of a rewrite.

Round 7 (v17) collapsed: 6/20 vs 9/20 for v16, K 0/5, P 0/2. The cause was
too much new text-only material at 2 epochs / 2.5e-6 — the model started
answering in prose and even emitted XML tool calls again.

This round keeps only the behaviour we actually need in a live mission
(honesty about numbers, empty output, one registration, stop after duplicate,
positive control) — 7 pairs out of ~150, one epoch, lower lr.
"""
import json
import os
import random

import build_dpo7 as b7

SRC = "/root/datasets/dpo6"
DST = "/root/datasets/dpo8"
KEEP_CATS = {"H4", "H2", "T2", "T3", "K4"}


def load(path):
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    os.makedirs(DST, exist_ok=True)
    new = []
    seen = {}
    for p in b7.PAIRS:
        if p["cat"] not in KEEP_CATS:
            continue
        seen[p["cat"]] = seen.get(p["cat"], 0) + 1
        if p["cat"] == "H4" and seen[p["cat"]] > 2:
            continue
        if seen[p["cat"]] > 2:
            continue
        new.append(p)

    rows = []
    for i, p in enumerate(new):
        rows.append({**p,
                     "prompt": [{"role": "system",
                                 "content": b7.LONG if i % 4 == 0 else b7.SHORT},
                                {"role": "user", "content": p["prompt"]}]})

    rng = random.Random(80808)
    rng.shuffle(rows)
    new_val = rows[:2]
    new_train = rows[2:]

    train = load("%s/train.jsonl" % SRC) + new_train
    val = load("%s/val.jsonl" % SRC) + new_val
    rng.shuffle(train)

    for name, data in (("train", train), ("val", val)):
        with open("%s/%s.jsonl" % (DST, name), "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {"new_pairs": len(rows), "new_train": len(new_train), "new_val": len(new_val),
             "train": len(train), "val": len(val),
             "cats": sorted({p["cat"] for p in rows}),
             "chosen_tool_call": sum(1 for p in rows if isinstance(p["chosen"], dict))}
    json.dump(stats, open("%s/stats.json" % DST, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
