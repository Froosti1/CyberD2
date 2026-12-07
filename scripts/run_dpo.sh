#!/bin/bash
# DPO on top of merged v9 -> merge -> GGUF -> Q4_K_M -> glm-4.7-flash-ft:v10
set -u
LOG=/root/dpo.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

# free VRAM held by loaded Ollama models, keep the service up for later create
for m in $(ollama ps | awk "NR>1{print \$1}"); do ollama stop "$m" 2>/dev/null; done
sleep 4
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader

rm -f /root/dpo.done /root/dpo.fail
rm -rf /root/train/dpo-lora /root/merge/v10 /root/merge/v10-f16.gguf /root/merge/v10-Q4_K_M.gguf

python3 /root/train_dpo.py \
  --model /root/merge/v9 \
  --train /root/datasets/dpo/train.jsonl \
  --val /root/datasets/dpo/val.jsonl \
  --out /root/train/dpo-lora \
  --epochs 3 --beta 0.1 --lr 5e-6 --accum 2 --max-len 1024 --rank 16 \
  || { touch /root/dpo.fail; exit 1; }

BASE_DIR=/root/merge/v9 ADAPTER_DIR=/root/train/dpo-lora OUT_DIR=/root/merge/v10 \
  python3 /root/merge_lora.py || { touch /root/dpo.fail; exit 1; }

cd /root/llama.cpp || { touch /root/dpo.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v10 --outfile /root/merge/v10-f16.gguf --outtype f16 \
  || { touch /root/dpo.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v10-f16.gguf /root/merge/v10-Q4_K_M.gguf Q4_K_M 32 || { touch /root/dpo.fail; exit 1; }

cat > /root/Modelfile-v10 <<'EOF'
FROM /root/merge/v10-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v10 -f /root/Modelfile-v10 || { touch /root/dpo.fail; exit 1; }
touch /root/dpo.done
