#!/usr/bin/env python3
"""Download GLM-4.7-Flash safetensors + config for QLoRA training."""
import os
import time

from huggingface_hub import snapshot_download

os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "1")

REPO = os.environ.get("BASE_REPO", "zai-org/GLM-4.7-Flash")
DEST = "/root/hf/" + REPO.split("/")[-1]

t0 = time.time()
path = snapshot_download(
    repo_id=REPO,
    local_dir=DEST,
    allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "tokenizer*", "*.jinja"],
    ignore_patterns=["original/*", "*.pth", "*.bin", "consolidated*", "*.gguf"],
    max_workers=8,
)
print("DONE", path, "in %.1f min" % ((time.time() - t0) / 60))
