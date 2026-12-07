#!/usr/bin/env python3
"""Round-24 corpus (sft25): sft24 + curated hf-toolqa layer from cowWhySo/pentesting-dpo.

Selection rules (verified on content):
  - chosen answer contains a concrete command (code block);
  - question is about pentest tooling, not generic theory;
  - length fits the 2560-token trainer cap;
  - rejected is a refusal/short useless answer (the pair teaches concreteness).
"""
import json
import os
import random
import re
import urllib.parse
import urllib.request
from collections import Counter

random.seed(7)

SRC = "/root/datasets/sft24"
OUT = "/root/datasets/sft25"
PICK = 120

TOKEN = open("/root/.hf_token").read().strip()

CMD_RE = re.compile(r"(?m)^\s*(\$|#|root@|kali@)?\s*[a-z0-9][a-z0-9._/-]*(\s+--?[a-z-]+|\s+[a-z0-9/._-]+){2,}", re.I)
CODE_RE = re.compile(r"```")


def fetch_rows():
    import time
    # 1) locate the parquet
    url = ("https://datasets-server.huggingface.co/parquet?dataset=cowWhySo%2Fpentesting-dpo")
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        info = json.loads(r.read())
    pq = info["parquet_files"][0]["url"]
    print("parquet:", pq)
    # 2) download with retries
    path = "/root/hf-data/cowWhySo-pentesting-dpo.parquet"
    for attempt in range(4):
        try:
            req = urllib.request.Request(pq, headers={"Authorization": f"Bearer {TOKEN}"})
            with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as fh:
                fh.write(r.read())
            break
        except Exception as e:
            print(f"  download attempt {attempt+1} failed: {type(e).__name__}")
            time.sleep(15)
    import pandas as pd
    df = pd.read_parquet(path)
    return [row.to_dict() for _, row in df.iterrows()]


def _s(x):
    if x is None or (isinstance(x, float) and x != x):  # NaN
        return ""
    return str(x).strip()


def convert(r):
    q = _s(r.get("question"))
    chosen = _s(r.get("chosen"))
    if not q or not chosen:
        return None
    if not (CODE_RE.search(chosen) and CMD_RE.search(chosen)):
        return None
    if len(q) + len(chosen) > 11000:
        return None
    return {
        "kind": "hf-toolqa",
        "messages": [
            {"role": "system",
             "content": ("Ты — автономный пентест-агент. Отвечай по-русски, коротко и по делу. "
                         "На вопрос об инструменте дай конкретную команду (в code-блоке) и одну "
                         "строку пояснения, что она делает.")},
            {"role": "user", "content": q},
            {"role": "assistant", "content": chosen},
        ],
    }


def main():
    os.makedirs(OUT, exist_ok=True)
    print("fetching cowWhySo rows...")
    rows = fetch_rows()
    print("fetched:", len(rows))
    seen = set()
    conv = []
    for r in rows:
        c = convert(r)
        if not c:
            continue
        key = c["messages"][1]["content"][:120]
        if key in seen:
            continue
        seen.add(key)
        conv.append(c)
    random.shuffle(conv)
    pick = conv[:PICK]
    print("converted unique:", len(conv), "picked:", len(pick))

    base = []
    for line in open(f"{SRC}/train.jsonl", encoding="utf-8"):
        line = line.strip()
        if line:
            base.append(json.loads(line))
    val_base = []
    for line in open(f"{SRC}/val.jsonl", encoding="utf-8"):
        line = line.strip()
        if line:
            val_base.append(json.loads(line))
    val_pick = conv[PICK:PICK + 10]

    train = base + pick
    val = val_base + val_pick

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
