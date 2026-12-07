#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Standalone DPO trainer for GLM-4.7-Flash (no trl dependency).

Why hand-rolled: trl's install collides with system packages on this host, and
its DPOTrainer API changes between versions. The objective is small enough to
implement directly, which also keeps the tool-call masking identical to SFT.

Objective:  L = -log sigmoid( beta * [ (logp_pi(chosen) - logp_ref(chosen))
                                      - (logp_pi(rejected) - logp_ref(rejected)) ] )

Reference model = base weights frozen, LoRA adapter disabled (PEFT supports
`with adapter.disable():`), so no second 56 GB copy is needed.

Data format (JSONL): {"prompt": [...messages...], "chosen": "...", "rejected": "..."}
Loss is computed only over the response tokens (prompt tokens masked).
"""
import argparse
import json
import os
import random

import torch
import torch.nn.functional as F
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _render(tok, prompt_msgs, resp, tools=None):
    """Render prompt + one assistant response into token ids.

    The GLM template renders an assistant tool call as
        <|assistant|></think><tool_call>name<arg_key>..</arg_key>...
    Note it does NOT match the generation prompt, which ends with
    <|assistant|><think>. So the prompt must be taken as the common token prefix
    of the chosen and rejected renderings rather than from add_generation_prompt.
    """
    msg = {"role": "assistant", "content": ""}
    if isinstance(resp, dict):
        msg["content"] = resp.get("text") or ""
        if resp.get("tool_calls"):
            msg["tool_calls"] = resp["tool_calls"]
    else:
        msg["content"] = str(resp)
    kw = {"tools": tools} if tools else {}
    text = tok.apply_chat_template(prompt_msgs + [msg], tokenize=False,
                                   add_generation_prompt=False, **kw)
    return tok(text, add_special_tokens=False)["input_ids"]


def _common_prefix(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def encode_pair(tok, prompt_msgs, chosen, rejected, max_len, tools=None):
    """Return (prompt_ids, chosen_ids, rejected_ids).

    A response may be plain text or a structured tool call, given as
    {"text": ..., "tool_calls": [...]}, so DPO can prefer a real tool call over
    prose — the gap that made v11 narrate instead of act.
    """
    c_full = _render(tok, prompt_msgs, chosen, tools)
    r_full = _render(tok, prompt_msgs, rejected, tools)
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


def logprob(model, prompt_ids, resp_ids):
    """Sum log-prob of resp_ids given prompt_ids (batched as one sequence)."""
    ids = torch.tensor([prompt_ids + resp_ids], device=model.device)
    attn = torch.ones_like(ids)
    out = model(input_ids=ids, attention_mask=attn)
    logits = out.logits[0, len(prompt_ids) - 1:-1, :].float()
    targets = torch.tensor(resp_ids, device=model.device)
    lp = F.log_softmax(logits, dim=-1).gather(1, targets.unsqueeze(1)).squeeze(1)
    return lp.sum()


def collate(batch, tok, max_len):
    out = []
    for row in batch:
        p, c, r = encode_pair(tok, row["prompt"], row["chosen"], row["rejected"], max_len)
        out.append((p, c, r))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="/root/hf/GLM-4.7-Flash")
    ap.add_argument("--train", default="/root/datasets/dpo/train.jsonl")
    ap.add_argument("--val", default="/root/datasets/dpo/val.jsonl")
    ap.add_argument("--out", default="/root/train/dpo-lora")
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--beta", type=float, default=0.1)
    ap.add_argument("--lr", type=float, default=5e-6)
    ap.add_argument("--accum", type=int, default=2)
    ap.add_argument("--max-len", type=int, default=1536)
    ap.add_argument("--rank", type=int, default=16)
    a = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(a.model, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    print("[dpo] loading base", flush=True)
    model = AutoModelForCausalLM.from_pretrained(
        a.model, torch_dtype=torch.bfloat16, device_map="auto",
        trust_remote_code=True, attn_implementation="eager")
    model.config.use_cache = False

    targets = ["q_a_proj", "q_b_proj", "kv_a_proj_with_mqa", "kv_b_proj", "o_proj",
               "shared_experts.gate_proj", "shared_experts.up_proj", "shared_experts.down_proj"]
    cfg = LoraConfig(r=a.rank, lora_alpha=a.rank * 2, lora_dropout=0.05,
                     bias="none", task_type="CAUSAL_LM", target_modules=targets)
    model = get_peft_model(model, cfg)
    model.print_trainable_parameters()

    train = load_jsonl(a.train)
    val = load_jsonl(a.val) if os.path.exists(a.val) else []
    print(f"[dpo] pairs train={len(train)} val={len(val)}", flush=True)

    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=a.lr)
    rng = random.Random(1337)

    def evaluate():
        """Report DPO margin, not raw logprob.

        Raw logprob favours short answers (length bias), so a 0.0 accuracy here
        says nothing about preference. The honest metric is the same quantity the
        loss optimises: (logp_pi(c)-logp_ref(c)) - (logp_pi(r)-logp_ref(r)).
        """
        if not val:
            return None
        model.eval()
        acc, margins = 0, []
        with torch.no_grad():
            for row in val:
                p, c, r = encode_pair(tok, row["prompt"], row["chosen"], row["rejected"], a.max_len, row.get("tools"))
                lp_c = logprob(model, p, c).item()
                lp_r = logprob(model, p, r).item()
                with model.disable_adapter():
                    ref_c = logprob(model, p, c).item()
                    ref_r = logprob(model, p, r).item()
                margin = (lp_c - ref_c) - (lp_r - ref_r)
                margins.append(margin)
                acc += int(margin > 0)
        model.train()
        return acc / len(val), sum(margins) / len(margins)

    model.train()
    step = 0
    for epoch in range(a.epochs):
        rng.shuffle(train)
        running = 0.0
        for i, row in enumerate(train):
            p, c, r = encode_pair(tok, row["prompt"], row["chosen"], row["rejected"], a.max_len, row.get("tools"))

            lp_c = logprob(model, p, c)
            lp_r = logprob(model, p, r)

            with torch.no_grad(), model.disable_adapter():
                ref_c = logprob(model, p, c)
                ref_r = logprob(model, p, r)

            margin = (lp_c - ref_c) - (lp_r - ref_r)
            loss = -F.logsigmoid(a.beta * margin) / a.accum
            loss.backward()
            running += loss.item() * a.accum

            if (i + 1) % a.accum == 0:
                torch.nn.utils.clip_grad_norm_(
                    [p for p in model.parameters() if p.requires_grad], 1.0)
                opt.step()
                opt.zero_grad(set_to_none=True)
                step += 1
                if step % 5 == 0:
                    print(f"[dpo] ep{epoch+1} step{step} loss={running/ (i%a.accum + a.accum):.4f} "
                          f"margin={margin.item():+.3f}", flush=True)
                    running = 0.0

        ev = evaluate()
        print(f"[dpo] epoch {epoch+1} done, eval={ev}", flush=True)

    os.makedirs(a.out, exist_ok=True)
    model.save_pretrained(a.out)
    print("[dpo] saved", a.out, flush=True)


if __name__ == "__main__":
    main()
