#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dump per-pair log-probabilities so DPO margins can be combined offline.

A DPO margin needs two models (policy and reference). Loading two 56 GB merges at
once does not fit in 96 GB of VRAM, so each model is scored separately and the
margins are combined afterwards by dpo_combine.py.

  eval_dpo.py --model /root/merge/v10 --dump /root/evidence/lp_v10.json
"""
import argparse
import json

import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer


def encode(tok, prompt_msgs, text, max_len):
    p = tok.apply_chat_template(prompt_msgs, tokenize=False, add_generation_prompt=True)
    p_ids = tok(p, add_special_tokens=False)["input_ids"]
    full = tok(p + text, add_special_tokens=False)["input_ids"]
    r = full[len(p_ids):]
    room = max(16, max_len - len(p_ids))
    return p_ids, r[:room]


@torch.no_grad()
def logprob(model, p_ids, r_ids):
    ids = torch.tensor([p_ids + r_ids], device=model.device)
    out = model(input_ids=ids, attention_mask=torch.ones_like(ids))
    logits = out.logits[0, len(p_ids) - 1:-1, :].float()
    tgt = torch.tensor(r_ids, device=model.device)
    return F.log_softmax(logits, dim=-1).gather(1, tgt.unsqueeze(1)).squeeze(1).sum().item()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--test", default="/root/datasets/dpo2/test.jsonl")
    ap.add_argument("--dump", required=True)
    ap.add_argument("--max-len", type=int, default=1024)
    a = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(a.model, trust_remote_code=True)
    rows = [json.loads(l) for l in open(a.test, encoding="utf-8") if l.strip()]

    model = AutoModelForCausalLM.from_pretrained(
        a.model, torch_dtype=torch.bfloat16, device_map="auto",
        trust_remote_code=True, attn_implementation="eager")
    model.eval()

    out = {}
    for row in rows:
        p, c = encode(tok, row["prompt"], row["chosen"], a.max_len)
        _, r = encode(tok, row["prompt"], row["rejected"], a.max_len)
        if not c or not r:
            continue
        out[row["id"]] = {"c": round(logprob(model, p, c), 4),
                          "r": round(logprob(model, p, r), 4)}

    json.dump({"model": a.model, "pairs": out},
              open(a.dump, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"dumped {len(out)} pairs -> {a.dump}")


if __name__ == "__main__":
    main()
