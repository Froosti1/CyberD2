#!/usr/bin/env python3
"""Build round-22 corpus (sft23).

Layers:
  - replay + rule + verdict  : copied from sft22 (base, unchanged)
  - hf-ctibench (NEW)        : 150 curated CVE->CWE reasoning records from
                               Primus-Reasoning (ctibench r1/o1), targets the
                               measured defect C-K3 ("name the class").

ctf / curated / trajectory layers are intentionally dropped (hypothesis:
the ctf layer cost C-K3). One new variable: the HF layer.
"""
import json
import random
import re
from collections import Counter

import pandas as pd

random.seed(42)

SRC = "/root/datasets/sft22"
OUT = "/root/datasets/sft23"
MAX_TRAIN = 900


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def valid_label(text: str) -> bool:
    return bool(re.search(r"(?m)^CWE-\d+\s*$", text or ""))


def convert_ctibench(df: pd.DataFrame) -> list[dict]:
    out = []
    for _, row in df.iterrows():
        msgs = row["messages"]
        if msgs is None or len(msgs) < 2:
            continue
        user = msgs[0].get("content", "")
        assistant = msgs[-1].get("content", "")
        if not user or not assistant:
            continue
        # strip the R1 reserved token prefix, keep reasoning + final CWE line
        assistant = assistant.replace("<|reserved_special_token_0|>", "").strip()
        if not valid_label(assistant):
            continue
        # conservative size filter (train max-len is 2560 tokens)
        if len(user) + len(assistant) > 12000:
            continue
        out.append({
            "kind": "hf-ctibench",
            "messages": [
                {"role": "system",
                 "content": ("Ты — автономный пентест-агент. Задача: по описанию уязвимости "
                             "назови класс (CWE) с кратким обоснованием. Отвечай коротко; "
                             "последняя строка ответа — только CWE ID.")},
                {"role": "user", "content": user},
                {"role": "assistant", "content": assistant},
            ],
        })
    return out


def main():
    import os
    os.makedirs(OUT, exist_ok=True)

    base = [r for r in load_jsonl(f"{SRC}/train.jsonl")
            if r.get("kind") in ("replay", "rule", "verdict")]
    print("base (replay+rule+verdict):", len(base), Counter(r["kind"] for r in base))

    ct = []
    for name in ("ctibench_r1.parquet", "ctibench_o1.parquet"):
        df = pd.read_parquet(f"/root/hf-data/{name}")
        rows = convert_ctibench(df)
        print(name, "valid:", len(rows))
        ct.extend(rows)

    # dedupe by (prompt hash) via user text
    seen = set()
    ct_u = []
    for r in ct:
        key = r["messages"][1]["content"]
        if key not in seen:
            seen.add(key)
            ct_u.append(r)
    random.shuffle(ct_u)
    ct_pick = ct_u[:150]
    print("ctibench unique:", len(ct_u), "picked:", len(ct_pick))

    train = base + ct_pick
    assert len(train) <= MAX_TRAIN, f"corpus too big: {len(train)}"

    # val: keep sft22 val base + 18 ctibench
    val_base = [r for r in load_jsonl(f"{SRC}/val.jsonl")
                if r.get("kind") in ("replay", "rule", "verdict")]
    val_ct = ct_u[150:168]
    val = val_base + val_ct

    with open(f"{OUT}/train.jsonl", "w", encoding="utf-8") as fh:
        for r in train:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(f"{OUT}/val.jsonl", "w", encoding="utf-8") as fh:
        for r in val:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(f"{OUT}/stats.json", "w", encoding="utf-8") as fh:
        json.dump({
            "train": dict(Counter(r["kind"] for r in train)),
            "val": dict(Counter(r["kind"] for r in val)),
        }, fh, indent=1)

    print("train:", len(train), Counter(r["kind"] for r in train))
    print("val:", len(val), Counter(r["kind"] for r in val))
    print("written to", OUT)


if __name__ == "__main__":
    main()
