#!/bin/bash
set -u
LOG=/root/deps.log
exec >"$LOG" 2>&1
set -x
M=https://pypi.tuna.tsinghua.edu.cn/simple
export PIP_DEFAULT_TIMEOUT=600
export PIP_RETRIES=10

echo "=== torch runtime deps $(date -Is)"
pip3 install --break-system-packages --no-cache-dir -i $M \
  filelock typing-extensions sympy networkx jinja2 fsspec \
  nvidia-cuda-nvrtc-cu12 nvidia-cuda-runtime-cu12 nvidia-cuda-cupti-cu12 \
  nvidia-cudnn-cu12 nvidia-cublas-cu12 nvidia-cufft-cu12 nvidia-curand-cu12 \
  nvidia-cusolver-cu12 nvidia-cusparse-cu12 nvidia-cusparselt-cu12 \
  nvidia-nccl-cu12 nvidia-nvtx-cu12 nvidia-nvjitlink-cu12 triton 2>&1 | tail -8

echo "=== HF stack $(date -Is)"
pip3 install --break-system-packages --no-cache-dir -i $M \
  transformers datasets accelerate peft trl bitsandbytes \
  sentencepiece safetensors protobuf einops 2>&1 | tail -10

echo "=== verify $(date -Is)"
python3 - <<PY
import traceback
try:
    import torch
    print("TORCH", torch.__version__, "cuda", torch.version.cuda, "avail", torch.cuda.is_available(), "gpus", torch.cuda.device_count())
    for i in range(torch.cuda.device_count()):
        p = torch.cuda.get_device_properties(i)
        print(f"  gpu{i}: {p.name} {p.total_memory/1024**3:.1f}GiB sm_{p.major}{p.minor}")
    print("bf16:", torch.cuda.is_bf16_supported())
except Exception:
    traceback.print_exc()
for m in ("transformers","datasets","accelerate","peft","trl","bitsandbytes","safetensors","sentencepiece"):
    try:
        mod=__import__(m); print(f"{m:14s} {getattr(mod,__version__,?)}")
    except Exception as e:
        print(f"{m:14s} MISSING {type(e).__name__}")
PY
echo "=== DONE $(date -Is)"
touch /root/deps.done
