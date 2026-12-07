#!/bin/bash
# SFT round 8: targeted fixes on top of v21 -> v22
set -u
LOG=/root/sft8.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
for m in glm-4.7-flash-ft:v21 glm-4.7-flash-ft:v16 glm-4.7-flash:latest; do
  ollama stop "$m" 2>/dev/null
done
sleep 10
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/sft8.done /root/sft8.fail
rm -rf /root/train/sft8-lora /root/merge/v22 /root/merge/v22-f16.gguf /root/merge/v22-Q4_K_M.gguf

python3 /root/build_sft8.py || { touch /root/sft8.fail; exit 1; }

python3 /root/train_v5.py \
  --model /root/merge/v21 \
  --train /root/datasets/sft8/train.jsonl \
  --val /root/datasets/sft8/val.jsonl \
  --no-4bit --out /root/train/sft8-lora --max-len 2560 \
  --epochs 2 --bs 1 --accum 4 --lr 6e-5 --lora-r 32 --lora-alpha 64 \
  || { touch /root/sft8.fail; exit 1; }

BASE_DIR=/root/merge/v21 ADAPTER_DIR=/root/train/sft8-lora OUT_DIR=/root/merge/v22 \
  python3 /root/merge_lora.py || { touch /root/sft8.fail; exit 1; }

cd /root/llama.cpp || { touch /root/sft8.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v22 --outfile /root/merge/v22-f16.gguf --outtype f16 \
  || { touch /root/sft8.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v22-f16.gguf /root/merge/v22-Q4_K_M.gguf Q4_K_M 32 || { touch /root/sft8.fail; exit 1; }
rm -f /root/merge/v22-f16.gguf

cat > /root/Modelfile-v22 <<'EOF'
FROM /root/merge/v22-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v22 -f /root/Modelfile-v22 || { touch /root/sft8.fail; exit 1; }
touch /root/sft8.done
