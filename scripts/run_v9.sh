#!/bin/bash
# v9: class-rich corpus -> LoRA -> merge -> GGUF -> Q4_K_M -> Ollama
set -u
LOG=/root/v9.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | awk "NR>1{print \$1}"); do ollama stop "$m" 2>/dev/null; done
sleep 3
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/v9.fail /root/v9.done
rm -rf /root/train/v9-lora /root/merge/v9 /root/merge/v9-f16.gguf /root/merge/v9-Q4_K_M.gguf

python3 /root/train_v5.py \
  --train /root/datasets/own9/train.jsonl \
  --val /root/datasets/own9/val.jsonl \
  --no-4bit --out /root/train/v9-lora --max-len 2048 \
  --epochs 4 --bs 2 --accum 2 --lr 7e-5 || { touch /root/v9.fail; exit 1; }

BASE_DIR=/root/hf/GLM-4.7-Flash ADAPTER_DIR=/root/train/v9-lora OUT_DIR=/root/merge/v9 \
  python3 /root/merge_lora.py || { touch /root/v9.fail; exit 1; }

cd /root/llama.cpp || { touch /root/v9.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v9 --outfile /root/merge/v9-f16.gguf --outtype f16 \
  || { touch /root/v9.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v9-f16.gguf /root/merge/v9-Q4_K_M.gguf Q4_K_M 32 || { touch /root/v9.fail; exit 1; }

cat > /root/Modelfile-v9 <<'EOF'
FROM /root/merge/v9-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v9 -f /root/Modelfile-v9 || { touch /root/v9.fail; exit 1; }
touch /root/v9.done
