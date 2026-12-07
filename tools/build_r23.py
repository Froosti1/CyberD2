#!/usr/bin/env python3
"""Build round-23 corpus (sft24): sft22 minus the ctf layer, nothing added.

Isolates the open-task hypothesis: was C-K3 lost because of the CTFtime layer?
Round 22 changed two things at once (removed ctf/curated/trajectory AND added
150 hf-ctibench records) and the K category collapsed 4/5 -> 1/5, so attribution
is confounded. This round removes ONLY ctf.
"""
import json
import os
from collections import Counter

SRC = "/root/datasets/sft22"
OUT = "/root/datasets/sft24"


def load(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    train = [r for r in load(f"{SRC}/train.jsonl") if r.get("kind") != "ctf"]
    val = [r for r in load(f"{SRC}/val.jsonl") if r.get("kind") != "ctf"]
    write(f"{OUT}/train.jsonl", train)
    write(f"{OUT}/val.jsonl", val)
    with open(f"{OUT}/stats.json", "w", encoding="utf-8") as fh:
        json.dump({
            "train": dict(Counter(r["kind"] for r in train)),
            "val": dict(Counter(r["kind"] for r in val)),
        }, fh, indent=1)
    print("train:", len(train), Counter(r["kind"] for r in train))
    print("val:", len(val), Counter(r["kind"] for r in val))


if __name__ == "__main__":
    main()
