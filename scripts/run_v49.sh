#!/bin/bash
# QLoRA v49: 48 траекторий exploits_traj3 (обязательный report_vulnerability).
# Отличия от v48:
#   * датасет траекторий с вызовом отчёта и реальными req_ id в улике;
#   * train_qlora.py пропатчен: блоки <tool_call> берутся из рендера шаблона,
#     поэтому report_vulnerability попадает в loss (было 0/42, стало 42/42);
#   * динамический лимит VRAM вместо жёстких 21GiB.
# Ollama на время обучения остановлена: 4x RTX 4090 свободны.
set -u
OUT=/root/train/v49-lora
LOG=/root/train_v49.log
rm -rf "$OUT"
: > "$LOG"
export CUDA_VISIBLE_DEVICES=0,1,2,3
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
date -u >> "$LOG"
python3 /root/train_qlora.py \
  --train /root/datasets/exploits_traj3/train.jsonl \
  --val /root/datasets/exploits_traj3/val.jsonl \
  --out "$OUT" \
  --max-len 3072 \
  --epochs 6 \
  --lr 8e-5 \
  --bs 2 \
  --accum 2 \
  --lora-r 16 \
  --lora-alpha 32 \
  --no-4bit \
  --gpu 0,1,2,3 >> "$LOG" 2>&1
echo "TRAIN_EXIT $?" >> "$LOG"
date -u >> "$LOG"
touch /root/v49.done
