#!/bin/bash
# QLoRA v48: 117 траекторий (3 повтора на уровень), токен через grep -o.
set -u
OUT=/root/train/v48-lora
LOG=/root/train_v48.log
rm -rf "$OUT"
: > "$LOG"
export CUDA_VISIBLE_DEVICES=0,1,2,3
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
python3 /root/train_qlora.py \
  --train /root/datasets/exploits_traj2/train.jsonl \
  --val /root/datasets/exploits_traj2/val.jsonl \
  --out "$OUT" \
  --max-len 3072 \
  --epochs 4 \
  --lr 8e-5 \
  --bs 2 \
  --accum 2 \
  --lora-r 16 \
  --lora-alpha 32 \
  --no-4bit \
  --gpu 0,1,2,3 >> "$LOG" 2>&1
echo "TRAIN_EXIT $?" >> "$LOG"
