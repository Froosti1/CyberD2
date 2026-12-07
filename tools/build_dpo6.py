#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round-6 DPO mix: round-4 curriculum + round-5 error pairs.

Base model for this round is merged v13 (the current champion, which already
finishes a two-turn mission), so the pairs only need to add:
  * `description` on every bash call (F1) — the gate that broke v15;
  * literal copying of evidence ids (F2);
  * stop after a successful registration (F5);
  * no repeats on an unchanged command (F4);
  * one call per step (F3).
"""
import json
import os
import random

PARTS = ["/root/datasets/dpo4c/train.jsonl", "/root/datasets/dpo5/train.jsonl"]
VAL_PARTS = ["/root/datasets/dpo4c/val.jsonl", "/root/datasets/dpo5/val.jsonl"]
DST = "/root/datasets/dpo6"


def load(paths):
    rows = []
    for p in paths:
        if os.path.exists(p):
            rows += [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    return rows


def main():
    os.makedirs(DST, exist_ok=True)
    train = load(PARTS)
    val = load(VAL_PARTS)

    # de-duplicate by prompt+chosen so repeated paraphrases do not dominate
    seen, uniq = set(), []
    for r in train:
        k = (r["prompt"][-1]["content"], json.dumps(r["chosen"], ensure_ascii=False)[:120])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)

    rng = random.Random(161616)
    rng.shuffle(uniq)

    with open(f"{DST}/train.jsonl", "w", encoding="utf-8") as f:
        for r in uniq:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(f"{DST}/val.jsonl", "w", encoding="utf-8") as f:
        for r in val:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    # test set: error handling (the point of this round)
    if os.path.exists("/root/datasets/dpo5/test.jsonl"):
        with open(f"{DST}/test.jsonl", "w", encoding="utf-8") as f:
            for line in open("/root/datasets/dpo5/test.jsonl", encoding="utf-8"):
                f.write(line)

    stats = {"train": len(uniq), "val": len(val),
             "with_description": sum(1 for r in uniq
                                     if "description" in json.dumps(r["chosen"], ensure_ascii=False)),
             "chosen_tool_call": sum(1 for r in uniq if isinstance(r["chosen"], dict))}
    json.dump(stats, open(f"{DST}/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
