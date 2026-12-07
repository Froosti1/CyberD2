#!/bin/bash
# v6: registration-discipline corpus -> LoRA -> merge -> GGUF -> Q4_K_M -> Ollama model
set -u
LOG=/root/v7.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | awk "NR>1{print \$1}"); do ollama stop "$m" 2>/dev/null; done
systemctl stop ollama
sleep 5
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/v7.fail /root/v7.done
rm -rf /root/train/v7-lora /root/merge/v7 /root/merge/v7-f16.gguf /root/merge/v7-Q4_K_M.gguf

python3 /root/train_v5.py \
  --train /root/datasets/own7/train.jsonl \
  --val /root/datasets/own7/val.jsonl \
  --no-4bit --out /root/train/v7-lora --max-len 1536 \
  --epochs 5 --bs 2 --accum 2 --lr 8e-5 || { touch /root/v7.fail; exit 1; }

BASE_DIR=/root/hf/GLM-4.7-Flash ADAPTER_DIR=/root/train/v7-lora OUT_DIR=/root/merge/v7 \
  python3 /root/merge_lora.py || { touch /root/v7.fail; exit 1; }

cd /root/llama.cpp || { touch /root/v7.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v7 --outfile /root/merge/v7-f16.gguf --outtype f16 \
  || { touch /root/v7.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v7-f16.gguf /root/merge/v7-Q4_K_M.gguf Q4_K_M 32 || { touch /root/v7.fail; exit 1; }

systemctl start ollama
sleep 8
cat > /root/Modelfile-v7 <<'EOF'
FROM /root/merge/v7-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.3
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.08
EOF

ollama create glm-4.7-flash-ft:v7 -f /root/Modelfile-v7 || { touch /root/v7.fail; exit 1; }
touch /root/v7.done
