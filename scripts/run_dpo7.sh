#!/bin/bash
# Round 7: honesty/one-call/knowledge pairs on top of merged v16 -> v17
set -u
LOG=/root/dpo7.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
for m in glm-4.7-flash-ft:v16 glm-4.7-flash-ft:v15 glm-4.7-flash-ft:v13; do
  ollama stop "$m" 2>/dev/null
done
sleep 10
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/dpo7.done /root/dpo7.fail
rm -rf /root/train/dpo7-lora /root/merge/v17 /root/merge/v17-f16.gguf /root/merge/v17-Q4_K_M.gguf

python3 /root/build_dpo7.py || { touch /root/dpo7.fail; exit 1; }

python3 /root/train_dpo.py \
  --model /root/merge/v16 \
  --train /root/datasets/dpo7/train.jsonl \
  --val /root/datasets/dpo7/val.jsonl \
  --out /root/train/dpo7-lora \
  --epochs 2 --beta 0.1 --lr 2.5e-6 --accum 2 --max-len 1024 --rank 16 \
  || { touch /root/dpo7.fail; exit 1; }

BASE_DIR=/root/merge/v16 ADAPTER_DIR=/root/train/dpo7-lora OUT_DIR=/root/merge/v17 \
  python3 /root/merge_lora.py || { touch /root/dpo7.fail; exit 1; }

cd /root/llama.cpp || { touch /root/dpo7.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v17 --outfile /root/merge/v17-f16.gguf --outtype f16 \
  || { touch /root/dpo7.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v17-f16.gguf /root/merge/v17-Q4_K_M.gguf Q4_K_M 32 || { touch /root/dpo7.fail; exit 1; }
rm -f /root/merge/v17-f16.gguf

cat > /root/Modelfile-v17 <<'EOF'
FROM /root/merge/v17-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v17 -f /root/Modelfile-v17 || { touch /root/dpo7.fail; exit 1; }
touch /root/dpo7.done
