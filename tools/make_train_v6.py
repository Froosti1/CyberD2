#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Create train_v6.py: the proven pipeline with LoRA on the routed experts.

Why this change
---------------
The tensor inventory of the merged checkpoint shows what the model is made of:

    model.layers.N.mlp.experts.N.{gate_proj,up_proj,down_proj}.weight  2944 x 3
    model.layers.N.mlp.shared_experts.{gate_proj,up_proj,down_proj}      46 x 3
    model.layers.N.self_attn.{q_a,q_b,kv_a,kv_b,o}_proj                  47 x 5

46 layers x 64 routed experts = 2944 expert MLPs, plus one shared expert and the
attention stack. train_v5.py adapts only the attention and `shared_experts.*`,
i.e. one expert out of 65 - the routed experts that actually hold the model's
knowledge were never trained. Unsloth's MoE guidance is the opposite: put LoRA
on the expert projections (gate/up/down) and leave the router alone.

This script produces train_v6.py with an opt-in switch:
    TRAIN_EXPERTS=1  -> also adapt every gate_proj/up_proj/down_proj
                        (bare suffixes match both routed and shared experts)
    TRAIN_EXPERTS=0  -> exactly the old behaviour, for a controlled comparison

Nothing else changes: same data, same masking, same hyperparameters, same
optimizer, so a difference in the result is attributable to LoRA placement.
"""
import py_compile
import re
import shutil
import sys

SRC = "/root/train_v5.py"
DST = "/root/train_v6.py"

OLD = '''    targets = ["q_a_proj", "q_b_proj", "kv_a_proj_with_mqa", "kv_b_proj", "o_proj",
               "shared_experts.gate_proj", "shared_experts.up_proj", "shared_experts.down_proj"]'''

NEW = '''    base_targets = ["q_a_proj", "q_b_proj", "kv_a_proj_with_mqa", "kv_b_proj", "o_proj"]
    if os.environ.get("TRAIN_EXPERTS", "0") == "1":
        # Bare suffixes match BOTH mlp.experts.N.{gate,up,down}_proj (routed,
        # 64 per layer) and mlp.shared_experts.* - that is the point.
        # mlp.gate (the router) is deliberately NOT listed: adapting it is known
        # to damage MoE routing.
        targets = base_targets + ["gate_proj", "up_proj", "down_proj"]
        log("TRAIN_EXPERTS=1: LoRA на routed-экспертах (64 на слой) + shared + внимание")
    else:
        targets = base_targets + ["shared_experts.gate_proj",
                                  "shared_experts.up_proj",
                                  "shared_experts.down_proj"]
        log("TRAIN_EXPERTS=0: только внимание + shared expert (как в v5)")'''


def main():
    src = open(SRC, encoding="utf-8").read()
    if OLD not in src:
        print("не найден блок targets в train_v5.py")
        return 1
    # os may be imported on a shared line: "import argparse, json, math, os, re"
    if not re.search(r"^\s*(?:import\b.*\bos\b|from\s+os\s+import)", src, re.M):
        print("в train_v5.py нет импорта os — нужен для переключателя")
        return 1
    if "TRAIN_EXPERTS" in src:
        print("train_v5.py уже содержит переключатель")
        return 0

    out = src.replace(OLD, NEW, 1)

    # sanity checks before writing: both branches present, router untouched
    assert 'os.environ.get("TRAIN_EXPERTS", "0") == "1"' in out
    assert out.count('"gate_proj", "up_proj", "down_proj"') == 1
    assert "mlp.gate" not in out.split("targets = base_targets")[1][:400]
    assert out.count("targets = base_targets") == 2  # both branches

    shutil.copy2(SRC, DST + ".bak-" + "copy")
    open(DST, "w", encoding="utf-8").write(out)
    py_compile.compile(DST, doraise=True)
    print("train_v6.py создан и компилируется")
    print("ветки:", out.count("TRAIN_EXPERTS"), "| размер:", len(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
