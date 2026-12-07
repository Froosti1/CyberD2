#!/bin/bash
# SFT round 17 -> v30: replay + 12 successful trajectories + 14 judgement rules.
# Base v26 (16/20, +40). One epoch, low LR: correct the verdict logic, do not
# retrain what already works.
set -u
LOG=/root/sft17.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
sleep 8
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/sft17.done /root/sft17.fail
rm -rf /root/train/sft17-lora /root/merge/v30 /root/merge/v30-f16.gguf /root/merge/v30-Q4_K_M.gguf

python3 /root/build_sft17.py || { touch /root/sft17.fail; exit 1; }

python3 /root/train_v5.py \
  --model /root/merge/v26 \
  --train /root/datasets/sft17/train.jsonl \
  --val /root/datasets/sft17/val.jsonl \
  --no-4bit --out /root/train/sft17-lora --max-len 2560 \
  --epochs 1 --bs 1 --accum 4 --lr 1e-5 --lora-r 32 --lora-alpha 64 \
  || { touch /root/sft17.fail; exit 1; }

BASE_DIR=/root/merge/v26 ADAPTER_DIR=/root/train/sft17-lora OUT_DIR=/root/merge/v30 \
  python3 /root/merge_lora.py || { touch /root/sft17.fail; exit 1; }

cd /root/llama.cpp || { touch /root/sft17.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v30 --outfile /root/merge/v30-f16.gguf --outtype f16 \
  || { touch /root/sft17.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v30-f16.gguf /root/merge/v30-Q4_K_M.gguf Q4_K_M 32 || { touch /root/sft17.fail; exit 1; }
rm -f /root/merge/v30-f16.gguf

{
  echo "FROM /root/merge/v30-Q4_K_M.gguf"
  echo "RENDERER glm-4.7"
  echo "PARSER glm-4.7"
  echo "PARAMETER num_ctx 73728"
  echo "PARAMETER temperature 0.25"
  echo "PARAMETER top_p 0.9"
  echo "PARAMETER min_p 0.02"
  echo "PARAMETER repeat_penalty 1.05"
} > /root/Modelfile-v30

ollama create glm-4.7-flash-ft:v30 -f /root/Modelfile-v30 || { touch /root/sft17.fail; exit 1; }
touch /root/sft17.done
echo ROUND17 OK
