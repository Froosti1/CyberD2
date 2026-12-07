#!/bin/bash
# DPO round 3: preferred side = real tool call (104 pairs), base = merged v10 -> v12
set -u
LOG=/root/dpo3.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | awk "NR>1{print \$1}"); do ollama stop "$m" 2>/dev/null; done
sleep 4
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/dpo3.done /root/dpo3.fail
rm -rf /root/train/dpo3-lora /root/merge/v12 /root/merge/v12-f16.gguf /root/merge/v12-Q4_K_M.gguf

python3 /root/train_dpo.py \
  --model /root/merge/v10 \
  --train /root/datasets/dpo3/train.jsonl \
  --val /root/datasets/dpo3/val.jsonl \
  --out /root/train/dpo3-lora \
  --epochs 2 --beta 0.1 --lr 5e-6 --accum 2 --max-len 1024 --rank 16 \
  || { touch /root/dpo3.fail; exit 1; }

BASE_DIR=/root/merge/v10 ADAPTER_DIR=/root/train/dpo3-lora OUT_DIR=/root/merge/v12 \
  python3 /root/merge_lora.py || { touch /root/dpo3.fail; exit 1; }

cd /root/llama.cpp || { touch /root/dpo3.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v12 --outfile /root/merge/v12-f16.gguf --outtype f16 \
  || { touch /root/dpo3.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v12-f16.gguf /root/merge/v12-Q4_K_M.gguf Q4_K_M 32 || { touch /root/dpo3.fail; exit 1; }
rm -f /root/merge/v12-f16.gguf

cat > /root/Modelfile-v12 <<'EOF'
FROM /root/merge/v12-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v12 -f /root/Modelfile-v12 || { touch /root/dpo3.fail; exit 1; }
touch /root/dpo3.done
