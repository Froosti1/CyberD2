#!/bin/bash
# Ждём веса, проверяем пайплайн коротким прогоном, затем полное QLoRA-обучение.
set -u
LOG=/root/train-run.log
exec >"$LOG" 2>&1
set -x

for i in $(seq 1 180); do
  [ -f /root/hfdl.done ] && break
  sleep 20
done
if [ ! -f /root/hfdl.done ]; then echo "FATAL: weights not ready"; exit 3; fi
if [ -s /root/hfdl-verify.json ] && grep -q '"mismatch": \[\]' /root/hfdl-verify.json; then
  echo "weights verified"
else
  echo "WARN: verify mismatch"; cat /root/hfdl-verify.json 2>/dev/null
fi

export CUDA_VISIBLE_DEVICES=0
export TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=8

echo "=== SMOKE $(date -Is)"
timeout 1800 python3 /root/train_qlora.py --max-steps 2 --epochs 1 --out /root/train/smoke --max-len 1792
rc=$?
echo "SMOKE_RC=$rc"
if [ "$rc" -ne 0 ]; then
  echo "FATAL: smoke failed, полное обучение не запускаю"
  touch /root/train.fail
  exit 4
fi

echo "=== FULL $(date -Is)"
python3 /root/train_qlora.py --out /root/train/glm47flash-lora --max-len 1792 --epochs 12 --bs 2 --accum 2 --lr 8e-5
rc=$?
echo "FULL_RC=$rc"
[ "$rc" -eq 0 ] && touch /root/train.done || touch /root/train.fail
echo "=== END $(date -Is)"
