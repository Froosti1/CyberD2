#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Слияние LoRA-адаптера с базовой моделью в bf16 (CPU, 377 ГБ RAM) для последующей GGUF-квантования."""
import json, os, time
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = os.environ.get("BASE_DIR", "/root/hf/GLM-4.7-Flash")
ADAPTER = os.environ.get("ADAPTER_DIR", "/root/train/glm47flash-lora")
OUT = os.environ.get("OUT_DIR", "/root/merge/glm47ft")

t0 = time.time()
def log(m): print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)

log("loading tokenizer")
tok = AutoTokenizer.from_pretrained(BASE, trust_remote_code=False)

log("loading base (cpu, bf16)")
model = AutoModelForCausalLM.from_pretrained(
    BASE, dtype=torch.bfloat16, device_map={"": "cpu"}, low_cpu_mem_usage=True, trust_remote_code=False)
log(f"base loaded, footprint={model.get_memory_footprint()/1024**3:.1f}GiB")

log("attaching adapter")
pm = PeftModel.from_pretrained(model, ADAPTER)
log("merging")
merged = pm.merge_and_unload()
log("merge done")

os.makedirs(OUT, exist_ok=True)
log("saving merged")
merged.save_pretrained(OUT, safe_serialization=True, max_shard_size="4GB")
tok.save_pretrained(OUT)
json.dump({"base": BASE, "adapter": ADAPTER, "merged_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "seconds": round(time.time() - t0, 1)}, open(os.path.join(OUT, "merge_info.json"), "w"), indent=2)
log(f"DONE in {(time.time()-t0)/60:.1f} min")
open(os.environ.get("DONE_FILE", "/root/merge/merge.done"), "w").write("ok\n")
