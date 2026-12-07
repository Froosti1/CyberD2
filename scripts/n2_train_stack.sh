#!/bin/bash
# Install the fine-tuning stack (PyTorch CUDA + HF + PEFT/bnb) on 194.247.183.45
set -u
LOG=/root/train-stack.log
exec >"$LOG" 2>&1
set -x

echo "=== START $(date -Is)"
python3 --version
pip3 --version

echo "--- torch (cu12 wheels, no local nvcc needed)"
pip3 install --break-system-packages --timeout 300 --retries 5 \
  torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128 2>&1 | tail -8
echo "torch_rc=$?"

echo "--- HF stack"
pip3 install --break-system-packages --timeout 300 --retries 5 \
  transformers==4.57.1 datasets accelerate peft trl \
  bitsandbytes sentencepiece safetensors protobuf \
  "huggingface_hub[hf_transfer]" 2>&1 | tail -8
echo "hf_rc=$?"

echo "--- verify"
python3 - <<'PY'
import torch
print("torch", torch.__version__, "| cuda", torch.version.cuda, "| avail", torch.cuda.is_available())
print("gpus", torch.cuda.device_count())
for i in range(torch.cuda.device_count()):
    p = torch.cuda.get_device_properties(i)
    print(f"  gpu{i}: {p.name} {p.total_memory/1024**3:.1f} GiB sm_{p.major}{p.minor}")
import transformers, peft, datasets, accelerate, bitsandbytes
print("transformers", transformers.__version__)
print("peft", peft.__version__, "| datasets", datasets.__version__)
print("accelerate", accelerate.__version__, "| bnb", bitsandbytes.__version__)
print("bf16 supported:", torch.cuda.is_bf16_supported())
PY

echo "--- llama.cpp conversion tools (merge LoRA -> GGUF)"
ls -l /root/llama-src/convert_hf_to_gguf.py /root/llama-src/convert_lora_to_gguf.py 2>/dev/null
ls -l /root/llama-src/build/bin/llama-quantize 2>/dev/null
echo "=== DONE $(date -Is)"
touch /root/train-stack.done
