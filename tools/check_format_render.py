#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_format_render.py — приёмка формата без GPU.

Берёт tokenizer GLM-4.7-Flash и ту же функцию render_and_mask, что и
train_qlora.py, и проверяет на каждой траектории:
  * labels не пустые (иначе запись выкинется фильтром);
  * в отрендеренном тексте есть блок <tool_call>report_vulnerability...;
  * evidence_request_ids попадает в обучение (id виден в тексте);
  * доля supervised-токенов и покрытие последнего вызова.

Это доказывает, что датасет совместим с тренером, не занимая GPU.
"""
import json
import os
import sys

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
sys.path.insert(0, "/root")

from transformers import AutoTokenizer  # noqa: E402
from train_qlora import render_and_mask  # noqa: E402

DS = "/root/datasets/exploits_traj3"
MODEL = "/root/hf/GLM-4.7-Flash"
MAXLEN = 4096


def main():
    tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    rows, bad = [], []
    for name in ("train.jsonl", "val.jsonl"):
        path = os.path.join(DS, name)
        for ln, line in enumerate(open(path, encoding="utf-8"), 1):
            rec = json.loads(line)
            msgs = rec["messages"]
            out = render_and_mask(tok, msgs, MAXLEN)
            text = tok.apply_chat_template(msgs, tokenize=False,
                                           add_generation_prompt=False)
            if not out:
                bad.append((name, ln, "empty_labels"))
                continue
            sup = sum(1 for x in out["labels"] if x != -100)
            frac = sup / max(1, len(out["labels"]))
            has_report = "<tool_call>report_vulnerability" in text
            rep = [m for m in msgs if m.get("tool_calls") and
                   m["tool_calls"][0].get("name") == "report_vulnerability"]
            rid_ok = True
            if rep:
                rid = rep[0]["tool_calls"][0]["arguments"]["evidence_request_ids"][0]
                rid_ok = rid in text
                if not has_report:
                    bad.append((name, ln, "no_report_block"))
                if not rid_ok:
                    bad.append((name, ln, "id_not_rendered"))
            rep_sup = None
            if has_report:
                enc = tok(text, add_special_tokens=False,
                          return_offsets_mapping=True)
                a = text.index("<tool_call>report_vulnerability")
                b = text.index("</tool_call>", a) + len("</tool_call>")
                rep_sup = any(lbl != -100 and e > a and st < b
                              for (st, e), lbl in zip(enc["offset_mapping"],
                                                      out["labels"]))
                if not rep_sup:
                    bad.append((name, ln, "report_not_supervised"))
            cut = len(out["input_ids"]) >= MAXLEN
            rep_in = True
            if has_report:
                enc2 = tok(text, add_special_tokens=False,
                           return_offsets_mapping=True)
                b = text.index("</tool_call>",
                               text.index("<tool_call>report_vulnerability"))
                idx = [i for i, (st, e) in enumerate(enc2["offset_mapping"])
                       if st < b]
                rep_in = bool(idx) and max(idx) < MAXLEN
                if not rep_in:
                    bad.append((name, ln, "report_beyond_maxlen"))
            if cut:
                bad.append((name, ln, "truncated"))
            rows.append((name, ln, sup, round(frac, 3), has_report, rid_ok,
                         rep_sup))
    print(json.dumps({
        "records": len(rows), "bad": len(bad),
        "min_supervised": min(r[2] for r in rows) if rows else 0,
        "max_supervised": max(r[2] for r in rows) if rows else 0,
        "avg_supervised": round(sum(r[2] for r in rows) / max(1, len(rows)), 1),
        "with_report_block": sum(1 for r in rows if r[4]),
        "id_rendered": sum(1 for r in rows if r[5]),
        "report_supervised": sum(1 for r in rows if r[6]),
        "bad_samples": bad[:5],
    }, ensure_ascii=False, indent=2))
    print("FORMAT_OK" if not bad else "FORMAT_FAIL")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
