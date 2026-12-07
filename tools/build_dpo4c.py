#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round-4 curriculum: round-3 pairs (tool_call preference) + round-4 error pairs.

Why combine: round 3 taught "call a tool instead of narrating" but had no policy
for a tool that answers with an error, so v12 looped 16 times on
"duplicate registration". Round 4 alone (48 pairs) would be too narrow and risk
losing the tool-call preference; the union keeps both signals.

Test set is the round-4 test split (error handling), because that is what this
round is meant to prove. Round-3 test pairs are reported separately as a guard
against forgetting the earlier skill.
"""
import json
import os
import random

SRC3 = "/root/datasets/dpo3"
SRC4 = "/root/datasets/dpo4"
DST = "/root/datasets/dpo4c"


def load(path):
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    os.makedirs(DST, exist_ok=True)

    r3 = load(f"{SRC3}/train.jsonl") + load(f"{SRC3}/val.jsonl")
    r4 = load(f"{SRC4}/train.jsonl") + load(f"{SRC4}/val.jsonl")

    # re-id round-3 pairs so nothing collides with round-4 ids
    for r in r3:
        r["id"] = "R3-" + r["id"]
    for r in r4:
        r["id"] = "R4-" + r["id"]

    rows = r3 + r4
    rng = random.Random(9091)
    rng.shuffle(rows)

    n_val = max(12, len(rows) // 8)
    val, train = rows[:n_val], rows[n_val:]

    for name, data in (("train", train), ("val", val)):
        with open(f"{DST}/{name}.jsonl", "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # two test sets: error handling (primary) and tool-call preference (guard)
    for src, name in ((SRC4, "test_errors"), (SRC3, "test_toolcall")):
        data = load(f"{src}/test.jsonl")
        for r in data:
            r["id"] = ("R4-" if src == SRC4 else "R3-") + r["id"]
        with open(f"{DST}/{name}.jsonl", "w", encoding="utf-8") as f:
            for r in data:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {
        "train": len(train), "val": len(val),
        "from_round3": len(r3), "from_round4": len(r4),
        "chosen_tool_call": sum(1 for r in rows if isinstance(r["chosen"], dict)),
        "test_errors": len(load(f"{SRC4}/test.jsonl")),
        "test_toolcall": len(load(f"{SRC3}/test.jsonl")),
    }
    json.dump(stats, open(f"{DST}/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
