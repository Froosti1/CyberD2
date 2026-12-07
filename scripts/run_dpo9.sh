#!/bin/bash
# Round 7: mission-step corpus + operator lessons, merged v16 -> v19
set -u
LOG=/root/dpo9.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
for m in glm-4.7-flash-ft:v16 glm-4.7-flash-ft:v13 glm-4.7-flash-ft:v18 glm-4.7-flash-ft:v17; do
  ollama stop "$m" 2>/dev/null
done
sleep 10
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/dpo9.done /root/dpo9.fail
rm -rf /root/train/dpo9-lora /root/merge/v19 /root/merge/v19-f16.gguf /root/merge/v19-Q4_K_M.gguf

python3 /root/build_dpo9.py || { touch /root/dpo9.fail; exit 1; }

python3 /root/train_dpo.py \
  --model /root/merge/v16 \
  --train /root/datasets/dpo9/train.jsonl \
  --val /root/datasets/dpo9/val.jsonl \
  --out /root/train/dpo9-lora \
  --epochs 2 --beta 0.1 --lr 7e-7 --accum 2 --max-len 1024 --rank 16 \
  || { touch /root/dpo9.fail; exit 1; }

BASE_DIR=/root/merge/v16 ADAPTER_DIR=/root/train/dpo9-lora OUT_DIR=/root/merge/v19 \
  python3 /root/merge_lora.py || { touch /root/dpo9.fail; exit 1; }

cd /root/llama.cpp || { touch /root/dpo9.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v19 --outfile /root/merge/v19-f16.gguf --outtype f16 \
  || { touch /root/dpo9.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v19-f16.gguf /root/merge/v19-Q4_K_M.gguf Q4_K_M 32 || { touch /root/dpo9.fail; exit 1; }
rm -f /root/merge/v19-f16.gguf

cat > /root/Modelfile-v19 <<'EOF'
FROM /root/merge/v19-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v19 -f /root/Modelfile-v19 || { touch /root/dpo9.fail; exit 1; }
touch /root/dpo9.done
