#!/usr/bin/env python3
"""Надёжная докачка весов GLM-4.7-Flash через huggingface_hub (8 потоков, resume, verify)."""
import os, time, json, sys

os.environ.setdefault("HF_ENDPOINT", "https://huggingface.co")
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "60")
from huggingface_hub import snapshot_download, HfApi

REPO = "zai-org/GLM-4.7-Flash"
DEST = "/root/hf/GLM-4.7-Flash"
t0 = time.time()
print("endpoint", os.environ["HF_ENDPOINT"], flush=True)
try:
    path = snapshot_download(
        repo_id=REPO, local_dir=DEST, max_workers=8,
        allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "tokenizer*", "*.jinja"],
        ignore_patterns=["original/*", "*.pth", "*.bin", "consolidated*", "*.gguf"],
    )
    print("DONE", path, flush=True)
except Exception as e:
    print("ERROR", type(e).__name__, str(e)[:300], flush=True)
    sys.exit(1)

# сверка размеров с метаданными репозитория
api = HfApi()
info = api.model_info(REPO, files_metadata=True)
bad = []
for s in info.siblings:
    if not s.rfilename.endswith(".safetensors") or s.size is None:
        continue
    p = os.path.join(DEST, s.rfilename)
    have = os.path.getsize(p) if os.path.exists(p) else 0
    if have != s.size:
        bad.append((s.rfilename, have, s.size))
shards = [s for s in info.siblings if s.rfilename.endswith(".safetensors")]
total = sum(s.size or 0 for s in shards)
meta = {"shards": len(shards), "total_bytes": total, "mismatch": bad,
        "seconds": round(time.time() - t0, 1)}
json.dump(meta, open("/root/hfdl-verify.json", "w"), indent=2)
print("VERIFY " + json.dumps(meta), flush=True)
open("/root/hfdl.done", "w").write("ok\n")
