#!/bin/bash
# QLoRA-дообучение на датасете реальных эксплойтов DVWA (v46).
set -u
OUT=/root/train/v46-lora
LOG=/root/train_v46.log
rm -rf "$OUT"
: > "$LOG"
export CUDA_VISIBLE_DEVICES=0,1,2,3
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
python3 /root/train_qlora.py \
  --train /root/datasets/exploits/train.jsonl \
  --val /root/datasets/exploits/val.jsonl \
  --out "$OUT" \
  --max-len 2048 \
  --epochs 8 \
  --lr 8e-5 \
  --bs 2 \
  --accum 2 \
  --lora-r 16 \
  --lora-alpha 32 \
  --no-4bit \
  --gpu 0,1,2,3 >> "$LOG" 2>&1
echo "TRAIN_EXIT $?" >> "$LOG"
