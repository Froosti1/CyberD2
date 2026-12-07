#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round-5 SFT mix: single-turn knowledge + multi-turn loops.

Why the mix: a pure multi-turn set (20 trajectories) is too small to train on and
would erase the class knowledge from own9; a pure single-turn set is what caused
the "two short turns, no full mission" behaviour in the first place.

Composition:
  * own9 train (186 class/knowledge records)          x1
  * sft5 + sft5b multi-turn trajectories (20)         x3   (loop signal)
Validation: every 9th own9 record + the hand-written val trajectory.

Oversampling is deliberate and bounded at 3x: the loop shape is a different
syntax from single-turn records, so repetition here reinforces structure rather
than paraphrases (which is what made v7 overfit).
"""
import json
import os
import random

SRC9 = "/root/datasets/own9"
SRC5 = "/root/datasets/sft5"
SRC5B = "/root/datasets/sft5b"
DST = "/root/datasets/sft5c"
MULTI_REPEAT = 3


def load(path):
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    os.makedirs(DST, exist_ok=True)

    single_train = load(f"{SRC9}/train.jsonl")
    single_val = load(f"{SRC9}/val.jsonl")

    multi = load(f"{SRC5}/train.jsonl") + load(f"{SRC5B}/train.jsonl")
    multi_val = load(f"{SRC5}/val.jsonl") + load(f"{SRC5B}/val.jsonl")

    rows = []
    for r in single_train:
        rows.append({"id": r.get("id", "s"), "kind": "single", "messages": r["messages"]})
    for rep in range(MULTI_REPEAT):
        for r in multi:
            rows.append({"id": f"{r['id']}#r{rep}", "kind": "multi", "messages": r["messages"]})

    rng = random.Random(31337)
    rng.shuffle(rows)

    val = [{"id": r.get("id", "v"), "kind": "single", "messages": r["messages"]}
           for r in single_val]
    val += [{"id": r["id"], "kind": "multi", "messages": r["messages"]} for r in multi_val]

    for name, data in (("train", rows), ("val", val)):
        with open(f"{DST}/{name}.jsonl", "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {
        "train": len(rows), "val": len(val),
        "single_turn": sum(1 for r in rows if r["kind"] == "single"),
        "multi_turn": sum(1 for r in rows if r["kind"] == "multi"),
        "unique_multi": len(multi),
        "multi_repeat": MULTI_REPEAT,
        "tool_results_in_train": sum(1 for r in rows for m in r["messages"]
                                     if m["role"] == "tool"),
    }
    json.dump(stats, open(f"{DST}/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
