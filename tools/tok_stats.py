#!/usr/bin/env python3
"""Статистика токенов корпуса: длины, доля обучаемых токенов, число обрезаемых примеров."""
import json, statistics, sys
from transformers import AutoTokenizer

M = "/root/hf/GLM-4.7-Flash"
tok = AutoTokenizer.from_pretrained(M, trust_remote_code=True)
if tok.pad_token is None:
    tok.pad_token = tok.eos_token

rows = []
for split in ("train", "val"):
    for line in open(f"/root/datasets/own/{split}.jsonl"):
        rows.append(json.loads(line))

lens, sup, trunc_2048, trunc_3072, trunc_4096 = [], [], 0, 0, 0
texts = []
for r in rows:
    msgs = r["messages"]
    s = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
    ids = tok(s, add_special_tokens=False)["input_ids"]
    n = len(ids)
    lens.append(n)
    # доля токенов ассистента (грубая оценка по символам)
    a_chars = sum(len(m["content"]) for m in msgs if m["role"] == "assistant")
    t_chars = sum(len(m["content"]) for m in msgs)
    sup.append(a_chars / max(1, t_chars))
    trunc_2048 += n > 2048
    trunc_3072 += n > 3072
    trunc_4096 += n > 4096
    texts.append({"id": r.get("id"), "tokens": n})

lens.sort()
p = lambda q: lens[min(len(lens) - 1, int(len(lens) * q))]
print(json.dumps({
    "examples": len(rows),
    "tokens_total": sum(lens),
    "tokens_mean": round(statistics.mean(lens), 1),
    "tokens_median": p(0.5), "p90": p(0.9), "p99": p(0.99), "max": max(lens),
    "assistant_char_share": round(statistics.mean(sup), 3),
    "truncated_2048": trunc_2048, "truncated_3072": trunc_3072, "truncated_4096": trunc_4096,
}, ensure_ascii=False, indent=2))

# corpus.md для RAG
with open("/root/datasets/own/corpus.md", "w") as f:
    for r in rows:
        f.write(f"\n\n## Пример {r.get('id')}\n")
        for m in r["messages"]:
            f.write(f"\n**{m['role']}**\n\n{m['content']}\n")
print("corpus.md written")
