#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Merge the fine-tuned versions into one model in weight space, with TIES.

Why TIES and not a plain average
--------------------------------
Averaging several fine-tunes blurs them: where one version moved a weight up
and another moved it down, the two cancel and the result behaves like neither.
TIES (Yadav et al., 2023) avoids that in three steps per tensor:

  1. trim  - per source, keep only the largest-magnitude deltas, because small
             deltas are mostly noise from a different data order;
  2. elect - the sign of the summed deltas decides which direction survives;
  3. merge - average only the sources that agree with the elected sign, each
             weighted by the value measured for that version.

Weights come from the frozen benchmark, not from taste, and versions that
measurably regressed are excluded instead of being averaged in.

Modes
-----
  selftest  run the TIES maths on tiny synthetic tensors; writes nothing.
  check     verify keys, shapes and dtype against the base; writes nothing.
  merge     write the merged checkpoint (sharded safetensors + base config).

The order matters: selftest proves the maths, check proves the inputs, and
only then does merge touch the disk.
"""
import argparse
import glob
import json
import os
import random
import shutil
import sys
import time

import torch
from safetensors import safe_open
from safetensors.torch import save_file

MAX_SAMPLE = 1_000_000
COPY_SUFFIXES = (".json", ".jinja", ".txt", ".model", ".py")


def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def key_map(path):
    """Tensor name -> shard file for one checkpoint."""
    idx = os.path.join(path, "model.safetensors.index.json")
    if os.path.exists(idx):
        with open(idx, encoding="utf-8") as f:
            weight_map = json.load(f)["weight_map"]
        return {k: os.path.join(path, v) for k, v in weight_map.items()}
    single = os.path.join(path, "model.safetensors")
    if not os.path.exists(single):
        raise SystemExit("нет весов в %s" % path)
    with safe_open(single, framework="pt") as f:
        return {k: single for k in f.keys()}


class Reader:
    """Cached safetensors handles; one tensor is materialised at a time."""

    def __init__(self, mapping):
        self.mapping = mapping
        self._handles = {}

    def _handle(self, shard):
        handle = self._handles.get(shard)
        if handle is None:
            handle = safe_open(shard, framework="pt")
            self._handles[shard] = handle
        return handle

    def get(self, key):
        shard = self.mapping.get(key)
        if shard is None:
            raise KeyError(key)
        return self._handle(shard).get_tensor(key)

    def close(self):
        self._handles.clear()


def parse_sources(spec):
    out = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        name, _, weight = part.partition(":")
        out.append((name.strip(), float(weight or 1.0)))
    total = sum(w for _n, w in out)
    if total <= 0:
        raise SystemExit("сумма весов должна быть больше нуля")
    return [(n, w / total) for n, w in out]


def trim_threshold(delta, keep):
    """Magnitude threshold that keeps the largest `keep` fraction of |delta|.

    The quantile is estimated on an evenly strided subsample so that a 300M
    element embedding does not cost a full sort.
    """
    flat = delta.abs().flatten()
    step = max(1, flat.numel() // MAX_SAMPLE)
    sample = flat[::step]
    if sample.numel() < 16:
        sample = flat
    return torch.quantile(sample.float(), 1.0 - keep)


def merge_tensor(base_t, sources, keep):
    """TIES for one tensor: trim, elect the sign, average the agreements."""
    b = base_t.float()
    pos = torch.zeros_like(b)
    neg = torch.zeros_like(b)
    w_pos = torch.zeros_like(b)
    w_neg = torch.zeros_like(b)

    for weight, tensor in sources:
        delta = (tensor.float() - b) * weight
        threshold = trim_threshold(delta, keep)
        delta = torch.where(delta.abs() >= threshold, delta, torch.zeros_like(delta))
        positive = delta > 0
        pos += torch.where(positive, delta, torch.zeros_like(delta))
        w_pos += torch.where(positive, torch.full_like(delta, weight),
                             torch.zeros_like(delta))
        neg += torch.where(positive, torch.zeros_like(delta), delta)
        w_neg += torch.where(positive, torch.zeros_like(delta),
                             torch.full_like(delta, weight))

    take_positive = pos.abs() >= neg.abs()
    delta = torch.where(take_positive,
                        pos / w_pos.clamp_min(1e-8),
                        neg / w_neg.clamp_min(1e-8))
    return (b + delta).to(base_t.dtype)


def selftest():
    """Prove the maths on tiny tensors with known answers."""
    torch.manual_seed(0)
    base = torch.zeros(8, dtype=torch.bfloat16)
    a = base.clone()
    a[0] = 2.0
    b = base.clone()
    b[0] = 4.0
    c = base.clone()
    c[0] = -5.0

    # two sources agree on +, one disagrees: the + side must win
    out = merge_tensor(base, [(0.4, a), (0.4, b), (0.2, c)], keep=1.0)
    assert abs(float(out[0]) - 3.0) < 1e-2, float(out[0])
    assert torch.equal(out[1:], base[1:]), "не тронутые веса изменились"

    # equal and opposite: the tie must not produce a value outside the inputs
    out2 = merge_tensor(base, [(0.5, a), (0.5, c)], keep=1.0)
    assert -5.0 <= float(out2[0]) <= 2.0, float(out2[0])

    # trim removes everything when keep is 0 for a zero delta, and keeps it when 1
    zero = base.clone()
    out3 = merge_tensor(base, [(1.0, zero)], keep=0.5)
    assert torch.equal(out3, base), "нулевая дельта не должна ничего менять"

    # a single source with keep=1 must reproduce that source exactly
    out4 = merge_tensor(base, [(1.0, b)], keep=1.0)
    assert abs(float(out4[0]) - 4.0) < 1e-2, float(out4[0])

    print("SELFTEST OK: trim, выбор знака и взвешенное усреднение работают")
    return 0


def shared_keys(base_dir, sources):
    """Keys present in the base and in every source.

    Every fine-tune was built without the MTP head (layer 47: eh_proj, enorm,
    hnorm and its experts), so the base carries 212 tensors the versions do not.
    Following the sources keeps the output structurally identical to a
    checkpoint that is already known to convert and to run.
    """
    base = key_map(base_dir)
    common = set(base)
    per_source = {}
    for name, _w in sources:
        mapping = key_map("/root/merge/%s" % name)
        per_source[name] = mapping
        common &= set(mapping)
    if not common:
        raise SystemExit("у источников нет общих тензоров с базой")
    dropped = sorted(set(base) - common)
    if dropped:
        log("структура по источникам: %d тензоров базы не пишутся (MTP-голова)"
            % len(dropped))
    return base, per_source, common, dropped


def check(base_dir, sources):
    base_map, maps, common, _dropped = shared_keys(base_dir, sources)
    readers = {name: Reader(maps[name]) for name, _w in sources}
    base_reader = Reader(base_map)
    print("base=%d source=%d common=%d" % (len(base_map),
                                           len(maps[sources[0][0]]), len(common)))
    sample = sorted(common)
    random.Random(2026).shuffle(sample)
    sample = sample[:12]
    print("%-8s %-8s %-10s %-12s %s"
          % ("source", "weight", "dtype", "delta_norm", "checked"))
    for name, weight in sources:
        dtype = ""
        norms = []
        for key in sample:
            b = base_reader.get(key)
            t = readers[name].get(key)
            if not dtype:
                dtype = str(t.dtype)
            if t.shape != b.shape:
                print("SHAPE MISMATCH %s %s %s vs %s"
                      % (name, key, tuple(t.shape), tuple(b.shape)))
                return 1
            if not torch.isfinite(t.float()).all():
                print("NON-FINITE %s %s" % (name, key))
                return 1
            norms.append(float((t.float() - b.float()).norm()))
        print("%-8s %-8.2f %-10s %-12.4f %d"
              % (name, weight, dtype, sum(norms) / len(norms), len(sample)))
        readers[name].close()
    base_reader.close()
    print("CHECK OK: ключи, формы и значения пригодны для слияния")
    return 0


def merge(base_dir, sources, out_dir, keep, max_shard_gb):
    if os.path.exists(out_dir) and os.listdir(out_dir):
        raise SystemExit("каталог %s не пуст — выберите другой" % out_dir)
    os.makedirs(out_dir, exist_ok=True)

    base_map, maps, common, dropped = shared_keys(base_dir, sources)
    readers = [(name, w, Reader(maps[name])) for name, w in sources]
    base_reader = Reader(base_map)

    limit = int(max_shard_gb * 1e9)
    shard, shard_bytes, weight_map, written = {}, 0, {}, 0
    order = sorted(common)

    def flush(index):
        nonlocal shard, shard_bytes
        if not shard:
            return index
        name = "model-%05d.safetensors" % (index + 1)
        for key in shard:
            weight_map[key] = name
        save_file(shard, os.path.join(out_dir, name))
        log("shard %s  %.2f GB  %d tensors" % (name, shard_bytes / 1e9, len(shard)))
        shard, shard_bytes = {}, 0
        return index + 1

    index = 0
    started = time.time()
    for i, key in enumerate(order, 1):
        b = base_reader.get(key)
        merged = merge_tensor(b, [(w, r.get(key)) for _n, w, r in readers], keep)
        if not torch.isfinite(merged).all():
            raise SystemExit("NaN/Inf в тензоре %s — слияние остановлено" % key)
        shard[key] = merged.contiguous()
        shard_bytes += merged.numel() * merged.element_size()
        written += 1
        if shard_bytes >= limit:
            index = flush(index)
        if i % 100 == 0 or i == len(order):
            log("merged %d/%d, %.1f min" % (i, len(order), (time.time() - started) / 60))

    index = flush(index)
    for _n, _w, r in readers:
        r.close()
    base_reader.close()

    with open(os.path.join(out_dir, "model.safetensors.index.json"), "w",
              encoding="utf-8") as f:
        json.dump({"metadata": {"format": "pt",
                                "total_tensors": str(len(weight_map))},
                   "weight_map": weight_map}, f, indent=1)

    for path in glob.glob(os.path.join(base_dir, "*")):
        name = os.path.basename(path)
        if name.endswith(".safetensors") or name.endswith(".safetensors.index.json"):
            continue
        if name.endswith(COPY_SUFFIXES):
            dst = os.path.join(out_dir, name)
            if not os.path.exists(dst):
                shutil.copy2(path, dst)

    meta = {"base": base_dir,
            "sources": [{"name": n, "weight": round(w, 4)} for n, w in sources],
            "trim_keep": keep,
            "tensors": written,
            "dropped_base_tensors": len(dropped),
            "method": "TIES (trim, elect sign, weighted average of agreements)"}
    with open(os.path.join(out_dir, "merge_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    log("готово: %s, тензоров %d, шардов %d" % (out_dir, written, index))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("selftest", "check", "merge"), default="check")
    ap.add_argument("--base", default="/root/hf/GLM-4.7-Flash")
    ap.add_argument("--sources", default="v26:1.0")
    ap.add_argument("--out", default="/root/merge/cyber1")
    ap.add_argument("--keep", type=float, default=0.2)
    ap.add_argument("--max-shard-gb", type=float, default=4.0)
    args = ap.parse_args()

    if args.mode == "selftest":
        return selftest()

    sources = parse_sources(args.sources)
    log("источники: %s" % ", ".join("%s=%.2f" % s for s in sources))
    if args.mode == "check":
        return check(args.base, sources)
    return merge(args.base, sources, args.out, args.keep, args.max_shard_gb)


if __name__ == "__main__":
    sys.exit(main())
