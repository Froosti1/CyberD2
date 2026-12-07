#!/bin/bash
# SFT round 15: same frozen corpus that produced v26, two epochs, lower LR.
# No new rows: r14 showed that adding 20 narrow records shifts the style.
set -u
LOG=/root/sft15.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
sleep 8
nvidia-smi --query-gpu=memory.used --format=csv,noheader

rm -f /root/sft15.done /root/sft15.fail
rm -rf /root/train/sft15-lora /root/merge/v28 /root/merge/v28-f16.gguf /root/merge/v28-Q4_K_M.gguf

python3 /root/train_v5.py \
  --model /root/merge/v26 \
  --train /root/datasets/sft13/train.jsonl \
  --val /root/datasets/sft13/val.jsonl \
  --no-4bit --out /root/train/sft15-lora --max-len 2560 \
  --epochs 2 --bs 1 --accum 4 --lr 1.5e-5 --lora-r 32 --lora-alpha 64 \
  || { touch /root/sft15.fail; exit 1; }

BASE_DIR=/root/merge/v26 ADAPTER_DIR=/root/train/sft15-lora OUT_DIR=/root/merge/v28 \
  python3 /root/merge_lora.py || { touch /root/sft15.fail; exit 1; }

cd /root/llama.cpp || { touch /root/sft15.fail; exit 1; }
python3 convert_hf_to_gguf.py /root/merge/v28 --outfile /root/merge/v28-f16.gguf --outtype f16 \
  || { touch /root/sft15.fail; exit 1; }
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v28-f16.gguf /root/merge/v28-Q4_K_M.gguf Q4_K_M 32 || { touch /root/sft15.fail; exit 1; }
rm -f /root/merge/v28-f16.gguf

sed 's/v27/v28/g' /root/Modelfile-v27 > /root/Modelfile-v28
ollama create glm-4.7-flash-ft:v28 -f /root/Modelfile-v28 || { touch /root/sft15.fail; exit 1; }

touch /root/sft15.done
echo "ROUND15 OK"
