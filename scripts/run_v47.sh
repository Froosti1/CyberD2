#!/bin/bash
# QLoRA на траекториях с tool_calls (v47): логин -> уровень -> эксплойт -> регистрация.
set -u
OUT=/root/train/v47-lora
LOG=/root/train_v47.log
rm -rf "$OUT"
: > "$LOG"
export CUDA_VISIBLE_DEVICES=0,1,2,3
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
python3 /root/train_qlora.py \
  --train /root/datasets/exploits_traj/train.jsonl \
  --val /root/datasets/exploits_traj/val.jsonl \
  --out "$OUT" \
  --max-len 3072 \
  --epochs 6 \
  --lr 8e-5 \
  --bs 1 \
  --accum 4 \
  --lora-r 16 \
  --lora-alpha 32 \
  --no-4bit \
  --gpu 0,1,2,3 >> "$LOG" 2>&1
echo "TRAIN_EXIT $?" >> "$LOG"
