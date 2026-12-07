#!/usr/bin/env python3
"""Create /root/train_v5.py: train_qlora.py with tool-call aware loss masking.

The v4 masker located assistant text via m["content"]; assistant messages that
carry tool_calls have empty content, so their rendered <tool_call> block would
receive no loss. Here assistant spans are derived from incremental template
rendering, which covers text, tool calls and the </think> prefix alike.
"""
import re

SRC = "/root/train_qlora.py"
DST = "/root/train_v5.py"

NEW_FN = '''def render_and_mask(tok, messages, max_len):
    """Возвращает input_ids и labels: loss только на ответах assistant (вкл. tool_call)."""
    spans = []
    prev = ""
    additive = True
    for i in range(len(messages)):
        cur = tok.apply_chat_template(messages[:i + 1], tokenize=False,
                                      add_generation_prompt=False)
        if not cur.startswith(prev):
            additive = False
            break
        if messages[i].get("role") == "assistant":
            spans.append((len(prev), len(cur)))
        prev = cur

    if not additive:
        prev = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=False)
        spans = []
        cursor = 0
        for m in messages:
            if m.get("role") != "assistant":
                continue
            content = m.get("content") or ""
            probe = content[:60]
            if not probe:
                continue
            i = prev.find(probe, cursor)
            if i >= 0:
                spans.append((i, i + len(content)))
                cursor = i + len(content)

    text = prev
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True, truncation=False)
    ids, offs = enc["input_ids"], enc["offset_mapping"]

    labels = []
    for (s, e), tid in zip(offs, ids):
        labels.append(tid if any(s >= a and e <= b and e > a for a, b in spans) else -100)

    ids, labels = ids[:max_len], labels[:max_len]
    if all(l == -100 for l in labels):
        return None
    return {"input_ids": ids, "labels": labels, "attention_mask": [1] * len(ids)}


'''

src = open(SRC, encoding="utf-8").read()

start = src.find("def render_and_mask(")
end = src.find("class Collator:")
if start < 0 or end < 0 or end <= start:
    raise SystemExit("markers not found")

out = src[:start] + NEW_FN + src[end:]
open(DST, "w", encoding="utf-8").write(out)

import py_compile

py_compile.compile(DST, doraise=True)
print("written", DST, "len", len(out))
