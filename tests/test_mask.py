#!/usr/bin/env python3
"""Проверка маскирования: обучаемые токены должны совпадать с ответами ассистента."""
import json, sys
sys.path.insert(0, "/root")
from transformers import AutoTokenizer
from train_qlora import render_and_mask

tok = AutoTokenizer.from_pretrained("/root/hf/GLM-4.7-Flash", trust_remote_code=True)
rows = [json.loads(l) for l in open("/root/datasets/own/train.jsonl")][:4]
for r in rows:
    out = render_and_mask(tok, r["messages"], 1792)
    if not out:
        print(r["id"], "NO SUPERVISION"); continue
    ids, lab = out["input_ids"], out["labels"]
    sup = [i for i, l in enumerate(lab) if l != -100]
    dec = tok.decode([ids[i] for i in sup])
    print(f'{r["id"]:10s} tokens={len(ids):5d} supervised={len(sup):5d} '
          f'share={len(sup)/len(ids):.2f} starts={dec[:60]!r}')
