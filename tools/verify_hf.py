#!/usr/bin/env python3
"""Verify the downloaded model tree is complete enough to load."""
import glob
import json
import os
import sys

ROOT = "/root/hf/GLM-4.7-Flash"

cfg_path = os.path.join(ROOT, "config.json")
if not os.path.exists(cfg_path):
    sys.exit("config.json missing")

cfg = json.load(open(cfg_path, encoding="utf-8"))
print("architectures:", cfg.get("architectures"))
print("model_type:", cfg.get("model_type"))
print("layers:", cfg.get("num_hidden_layers"), "| experts:", cfg.get("n_routed_experts"),
      "| hidden:", cfg.get("hidden_size"))

shards = sorted(glob.glob(os.path.join(ROOT, "*.safetensors")))
total = sum(os.path.getsize(f) for f in shards)
print("shards: %d | %.1f GB" % (len(shards), total / 1e9))

idx = glob.glob(os.path.join(ROOT, "*.safetensors.index.json"))
if idx:
    meta = json.load(open(idx[0], encoding="utf-8"))
    wanted = set(meta["weight_map"].values())
    have = {os.path.basename(s) for s in shards}
    missing = sorted(wanted - have)
    print("index shards: %d | missing: %d" % (len(wanted), len(missing)))
    for m in missing[:10]:
        print("  MISSING", m)
else:
    print("WARN: no safetensors index")

for f in ("tokenizer.json", "tokenizer_config.json"):
    p = os.path.join(ROOT, f)
    print(("%-22s %s" % (f, "ok" if os.path.exists(p) else "MISSING")))
