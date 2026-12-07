#!/bin/bash
# QLoRA v50: расширенный датасет exploits_traj5 (high 48 + medium 43 = 91 запись).
# Отличия от v49:
#   * medium-траектории с реальными обходами уровня (13 команд COVER_CMD_MEDIUM);
#   * repair-записи уровня medium (;) и высокого (кавычки/скобки) — модель видит
#     реакцию гейта и исправление;
#   * тот же train_qlora.py с маскированием tool_call, поэтому
#     report_vulnerability остаётся в loss.
# Ollama и шим остановлены на время обучения: 4x RTX 4090 свободны.
set -u
OUT=/root/train/v50-lora
LOG=/root/train_v50.log
rm -rf "$OUT"
: > "$LOG"
export CUDA_VISIBLE_DEVICES=0,1,2,3
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
systemctl stop llm-shim-ollama 2>/dev/null
systemctl stop ollama 2>/dev/null
sleep 3
date -u >> "$LOG"
python3 /root/train_qlora.py \
  --train /root/datasets/exploits_traj5/train.jsonl \
  --val /root/datasets/exploits_traj5/val.jsonl \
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
touch /root/v50.done
