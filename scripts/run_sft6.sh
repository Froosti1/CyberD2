#!/bin/bash
# Block B1: SFT round 6 (254 records, discipline) -> glm-4.7-flash-ft:v15
set -u
LOG=/root/sft6.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
for m in glm-4.7-flash-ft:v13 glm-4.7-flash-ft:v14 glm-4.7-flash-ft:v12 glm-4.7-flash:latest; do
  ollama stop "$m" 2>/dev/null
done
sleep 8
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/sft6.done /root/sft6.fail
rm -rf /root/train/sft6-lora /root/merge/v15 /root/merge/v15-f16.gguf /root/merge/v15-Q4_K_M.gguf

python3 /root/train_v5.py \
  --train /root/datasets/sft6/train.jsonl \
  --val /root/datasets/sft6/val.jsonl \
  --no-4bit --out /root/train/sft6-lora --max-len 2048 \
  --epochs 2 --bs 1 --accum 4 --lr 9e-5 --lora-r 32 --lora-alpha 64 \
  || { touch /root/sft6.fail; exit 1; }

BASE_DIR=/root/hf/GLM-4.7-Flash ADAPTER_DIR=/root/train/sft6-lora OUT_DIR=/root/merge/v15 \
  python3 /root/merge_lora.py || { touch /root/sft6.fail; exit 1; }

cd /root/llama.cpp || { touch /root/sft6.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v15 --outfile /root/merge/v15-f16.gguf --outtype f16 \
  || { touch /root/sft6.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v15-f16.gguf /root/merge/v15-Q4_K_M.gguf Q4_K_M 32 || { touch /root/sft6.fail; exit 1; }
rm -f /root/merge/v15-f16.gguf

cat > /root/Modelfile-v15 <<'EOF'
FROM /root/merge/v15-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v15 -f /root/Modelfile-v15 || { touch /root/sft6.fail; exit 1; }
touch /root/sft6.done
