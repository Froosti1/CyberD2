#!/bin/bash
# Полное обучение LoRA на GLM-4.7-Flash (bf16, 4 GPU) + лог метрик.
set -u
LOG=/root/full-train.log
exec >"$LOG" 2>&1
set -x

export CUDA_VISIBLE_DEVICES=0,1,2,3
export TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

rm -rf /root/train/glm47flash-lora
python3 /root/train_qlora.py --no-4bit \
  --out /root/train/glm47flash-lora \
  --max-len 1536 --epochs 10 --bs 2 --accum 2 --lr 8e-5
rc=$?
echo "FULL_RC=$rc"
[ "$rc" -eq 0 ] && touch /root/train.done || touch /root/train.fail
echo "=== END $(date -Is)"
