#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dump per-pair log-probabilities for DPO margins (round-3 aware).

Round-3 pairs may put a structured tool call in `chosen`, so the prompt is taken
as the common token prefix of the chosen/rejected renderings (same rule as
train_dpo.py). Two 56 GB merges do not fit in 96 GB of VRAM at once, so each
model is scored separately and dpo_combine.py subtracts the reference.

  eval_dpo3.py --model /root/merge/v12 --test /root/datasets/dpo3/test.jsonl \
               --dump /root/evidence/lp_v12.json
"""
import argparse
import json

import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer


def _render(tok, prompt_msgs, resp):
    msg = {"role": "assistant", "content": ""}
    if isinstance(resp, dict):
        msg["content"] = resp.get("text") or ""
        if resp.get("tool_calls"):
            msg["tool_calls"] = resp["tool_calls"]
    else:
        msg["content"] = str(resp)
    text = tok.apply_chat_template(prompt_msgs + [msg], tokenize=False,
                                   add_generation_prompt=False)
    return tok(text, add_special_tokens=False)["input_ids"]


def _common_prefix(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def encode_pair(tok, prompt_msgs, chosen, rejected, max_len):
    c_full = _render(tok, prompt_msgs, chosen)
    r_full = _render(tok, prompt_msgs, rejected)
    k = _common_prefix(c_full, r_full)
    p_ids = c_full[:k]
    c_ids = c_full[k:]
    r_ids = r_full[k:]
    room = max_len - len(p_ids)
    if room < 32:
        p_ids = p_ids[-max_len // 2:]
        room = max_len - len(p_ids)
    c_ids = c_ids[:max(8, room)]
    r_ids = r_ids[:max(8, room)]
    return p_ids, c_ids, r_ids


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
    ap.add_argument("--test", default="/root/datasets/dpo3/test.jsonl")
    ap.add_argument("--dump", required=True)
    ap.add_argument("--max-len", type=int, default=1024)
    a = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(a.model, trust_remote_code=True)
    rows = [json.loads(l) for l in open(a.test, encoding="utf-8") if l.strip()]

    model = AutoModelForCausalLM.from_pretrained(
        a.model, torch_dtype=torch.bfloat16, device_map="auto",
        trust_remote_code=True, attn_implementation="eager")
    model.eval()

    out, bad = {}, 0
    for row in rows:
        p, c, r = encode_pair(tok, row["prompt"], row["chosen"], row["rejected"], a.max_len)
        if not c or not r:
            bad += 1
            continue
        out[row["id"]] = {"c": round(logprob(model, p, c), 4),
                          "r": round(logprob(model, p, r), 4)}

    json.dump({"model": a.model, "pairs": out},
              open(a.dump, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"dumped {len(out)} pairs (skipped {bad}) -> {a.dump}")


if __name__ == "__main__":
    main()
