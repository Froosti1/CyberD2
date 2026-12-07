#!/usr/bin/env python3
"""Verify GLM-4.7-Flash download: config, index coverage, shard sizes, zip magic."""
import json
import os
import sys
import zipfile

D = "/root/hf/GLM-4.7-Flash"
ok = True

cfg_path = os.path.join(D, "config.json")
if not os.path.exists(cfg_path):
    print("config.json missing")
    sys.exit(1)
cfg = json.load(open(cfg_path))
print("arch:", cfg.get("architectures"), "model_type:", cfg.get("model_type"))
print("layers:", cfg.get("num_hidden_layers"), "hidden:", cfg.get("hidden_size"),
      "experts:", cfg.get("n_routed_experts"), "ctx:", cfg.get("max_position_embeddings"))

idx_path = os.path.join(D, "model.safetensors.index.json")
if not os.path.exists(idx_path):
    print("index missing")
    sys.exit(1)
idx = json.load(open(idx_path))
shards = sorted(set(idx["weight_map"].values()))
print("index shards:", len(shards), "tensors:", len(idx["weight_map"]))

total = 0
for s in shards:
    p = os.path.join(f, s) if False else os.path.join(D, s)
    if not os.path.exists(p):
        print("MISSING", s)
        total_missing = 1
        continue
    sz = os.path.getsize(p)
    total += sz
    if sz < 1_000_000:
        print("SHORT", s, sz)
    else:
        try:
            with open(p, "rb") as fh:
                magic = f.read(4)
            if magic[:2] != b"PK":
                print("BADMAGIC", s, magic)
        except Exception as e:
            print("ERR", s, e)

print("total bytes", total, "=", round(total / 1e9, 1), "GB")
if total < 60_000_000_000:
    print("WARN total smaller than expected (~62.4GB)")
else:
    print("SIZE_OK")
