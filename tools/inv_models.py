#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only inventory: which versions can be merged in weight space.

Nothing is written or changed. The point is to decide, from facts, which
versions are full HF checkpoints (mergeable), which exist only as GGUF
(benchmarkable but not mergeable), and how much disk a merge would need.
"""
import glob
import json
import os
import subprocess


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return "%.1f%s" % (n, unit)
        n /= 1024.0


def dir_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def safetensors_keys(path):
    """Global tensor names of a sharded HF checkpoint, without loading weights."""
    idx = os.path.join(path, "model.safetensors.index.json")
    if os.path.exists(idx):
        with open(idx, encoding="utf-8") as f:
            return set(json.load(f)["weight_map"].keys())
    single = os.path.join(path, "model.safetensors")
    if os.path.exists(single):
        from safetensors import safe_open
        with safe_open(single, framework="pt") as f:
            return set(f.keys())
    return set()


def main():
    print("== HF checkpoints under /root/merge ==")
    merged = []
    for d in sorted(glob.glob("/root/merge/v*")):
        if not os.path.isdir(d):
            continue
        cfg = os.path.join(d, "config.json")
        shards = sorted(glob.glob(os.path.join(d, "*.safetensors")))
        if not os.path.exists(cfg):
            print("%-10s %-8s no config.json" % (os.path.basename(d), "-"))
            continue
        with open(cfg, encoding="utf-8") as f:
            c = json.load(f)
        size = sum(os.path.getsize(p) for p in shards)
        arch = c.get("architectures") or c.get("model_type")
        print("%-10s shards=%-3d %-8s dtype=%-8s arch=%s"
              % (os.path.basename(d), len(shards), human(size),
                 next(iter({c.get("torch_dtype") or c.get("dtype") or "?"})), arch))
        merged.append((os.path.basename(d), d, c, size))

    print("\n== tensor-key comparison (first checkpoint is the reference) ==")
    ref_name, ref_keys = None, None
    for name, path, _c, _s in merged:
        keys = safetensors_keys(path)
        if not keys:
            print("%-10s keys=0 (no weights found)" % name)
            continue
        if ref_keys is None:
            ref_name, ref_keys = name, keys
            print("%-10s keys=%d (reference)" % (name, len(keys)))
        else:
            same = keys == ref_keys
            print("%-10s keys=%d match=%s missing=%d extra=%d"
                  % (name, len(keys), same, len(ref_keys - keys), len(keys - ref_keys)))

    print("\n== LoRA adapters under /root/train ==")
    for d in sorted(glob.glob("/root/train/*-lora")):
        cfg = os.path.join(d, "adapter_config.json")
        if not os.path.isdir(d):
            continue
        if os.path.exists(cfg):
            with open(cfg, encoding="utf-8") as f:
                c = json.load(f)
            print("%-22s r=%-3s alpha=%-4s size=%s"
                  % (os.path.basename(d), c.get("r"), c.get("lora_alpha"),
                     human(dir_size(d))))
        else:
            print("%-22s (no adapter_config) size=%s"
                  % (os.path.basename(d), human(dir_size(d))))

    print("\n== base model ==")
    for cand in ("/root/hf/GLM-4.7-Flash", "/root/hf/GLM-4.7-Flash-Base"):
        if os.path.isdir(cand):
            cfg = os.path.join(cand, "config.json")
            d = {}
            if os.path.exists(cfg):
                with open(cfg, encoding="utf-8") as f:
                    d = json.load(f)
            print("%s dtype=%s size=%s" % (cand, d.get("torch_dtype") or d.get("dtype"),
                                           human(dir_size(cand))))
        else:
            print("%s absent" % cand)

    print("\n== disk ==")
    print(subprocess.run(["df", "-h", "/root"], capture_output=True, text=True)
          .stdout.strip().splitlines()[-1])

    print("\n== ollama tags ==")
    print(subprocess.run(["ollama", "list"], capture_output=True, text=True)
          .stdout.strip())

    print("\n== running work ==")
    ps = subprocess.run(["ps", "-eo", "etime,args"], capture_output=True, text=True).stdout
    for line in ps.splitlines():
        if any(k in line for k in ("train_v5", "merge_lora", "convert_hf",
                                   "llama-quantize", "bench_frozen", "run_one.sh")):
            print(" ", line.strip()[:120])


if __name__ == "__main__":
    main()
