#!/bin/bash
# SFT round 7: mission steps + operator knowledge, tools declared -> v21
set -u
LOG=/root/sft7.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
for m in glm-4.7-flash-ft:v20 glm-4.7-flash-ft:v19 glm-4.7-flash-ft:v16 glm-4.7-flash:latest; do
  ollama stop "$m" 2>/dev/null
done
sleep 10
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/sft7.done /root/sft7.fail
rm -rf /root/train/sft7-lora /root/merge/v21 /root/merge/v21-f16.gguf /root/merge/v21-Q4_K_M.gguf

python3 /root/build_sft7.py || { touch /root/sft7.fail; exit 1; }

python3 /root/train_v5.py \
  --model /root/hf/GLM-4.7-Flash \
  --train /root/datasets/sft7/train.jsonl \
  --val /root/datasets/sft7/val.jsonl \
  --no-4bit --out /root/train/sft7-lora --max-len 2560 \
  --epochs 2 --bs 1 --accum 4 --lr 8e-5 --lora-r 32 --lora-alpha 64 \
  || { touch /root/sft7.fail; exit 1; }

BASE_DIR=/root/hf/GLM-4.7-Flash ADAPTER_DIR=/root/train/sft7-lora OUT_DIR=/root/merge/v21 \
  python3 /root/merge_lora.py || { touch /root/sft7.fail; exit 1; }

cd /root/llama.cpp || { touch /root/sft7.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v21 --outfile /root/merge/v21-f16.gguf --outtype f16 \
  || { touch /root/sft7.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v21-f16.gguf /root/merge/v21-Q4_K_M.gguf Q4_K_M 32 || { touch /root/sft7.fail; exit 1; }
rm -f /root/merge/v21-f16.gguf

cat > /root/Modelfile-v21 <<'EOF'
FROM /root/merge/v21-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v21 -f /root/Modelfile-v21 || { touch /root/sft7.fail; exit 1; }
touch /root/sft7.done
