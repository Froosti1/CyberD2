#!/usr/bin/env python3
"""Smoke test: v5 masking must cover tool_call blocks, not just text."""
import json
import sys

from transformers import AutoTokenizer

MP = "/root/hf/GLM-4.7-Flash"
path = "/root/datasets/own5/train.jsonl"

src = open("/root/train_v5.py", encoding="utf-8").read()
cut = src.find("def main(")
ns = {}
exec(compile(src[:cut], "train_v5", "exec"), ns)  # noqa: S102 - local file
render_and_mask = ns["render_and_mask"]

tok = AutoTokenizer.from_pretrained(MP, trust_remote_code=True)

rows = [json.loads(l) for l in open(path, encoding="utf-8")]
checked = 0
for r in rows[:6]:
    out = render_and_mask(tok, r["messages"], 1536)
    if not out:
        print("SKIP (no labels):", r["id"])
        continue
    lab = out["labels"]
    sup = sum(1 for x in lab if x != -100)
    text = tok.decode([t for t, l in zip(out["input_ids"], lab) if l != -100],
                      skip_special_tokens=False)
    has_tc = "tool_call" in text or "<|tool" in text
    print(f"{r['id']}: tokens={len(out['input_ids'])} supervised={sup} "
          f"tool_token_in_loss={has_tc}")
    if not has_tc:
        print("   sample:", text[:160].replace("\n", " "))
    checked += 1

print("checked:", checked, "of", len(rows))
