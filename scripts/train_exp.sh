#!/bin/bash
# train_round.sh <dataset-dir> <out-name> <ollama-tag>
#   e.g.  train_round.sh sft20 v32 glm-4.7-flash-ft:v32
#
# Round 19 recipe, kept identical to the champion v26 except for one variable
# (the corpus), because the measured diagnosis is "data, not capacity":
#   base /root/merge/v26, LoRA on attention + shared experts (TRAIN_EXPERTS=0,
#   the same placement v26 was trained with), r=32, alpha=64, lr 1e-5, 1 epoch,
#   bs 1 x accum 4, dropout 0.05.
#
# After the merge the checkpoint is staged WITHOUT scoring_func, so the GGUF
# runs softmax gating, and the tag gets the champion's sampling parameters
# (temp 0.25 / top_p 0.9 / min_p 0.02 / repeat 1.05). Any score difference vs
# :latest is then attributable to the corpus alone.
set -u
DS="${1:?dataset}"
OUTNAME="${2:?out}"
TAG="${3:?tag}"
LOG=/root/train_${OUTNAME}.log
OUT=/root/train/${OUTNAME}-lora
MERGED=/root/merge/${OUTNAME}
: > "$LOG"
fail() { echo "FAIL: $*" | tee -a "$LOG"; touch /root/${OUTNAME}.fail; exit 1; }

echo "=== 0. free GPUs ===" | tee -a "$LOG"
for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
# ollama keeps models warm for ~5 min after the last request; the expert
# stack conversion needs ~2 GB headroom per GPU, and the v33 attempt died
# exactly there (CUDA OOM on GPU 1 with a stale runner holding 5-6 GB).
used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | sort -n | tail -1)
for i in $(seq 1 24); do
  [ "$used" -lt 2000 ] && break
  sleep 10
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | sort -n | tail -1)
done
if [ "${used:-9999}" -ge 2000 ]; then
  echo "VRAM still busy (${used} MiB) - killing llama-server compute apps" | tee -a "$LOG"
  for p in $(nvidia-smi --query-compute-apps=pid --format=csv,noheader); do
    kill -9 "$p" 2>/dev/null
  done
  sleep 8
fi
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader | tee -a "$LOG"

export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES=0,1,2,3
export TRAIN_EXPERTS=1

echo "=== 0b. stop ollama during training ===" | tee -a "$LOG"
for m in $(ollama ps 2>/dev/null | tail -n +2 | awk '{print $1}'); do
  ollama stop "$m" 2>/dev/null
done
systemctl stop ollama 2>/dev/null || true
pkill -f llama-server 2>/dev/null || true
sleep 10
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader | tee -a "$LOG"

echo "=== 1. train on $DS ===" | tee -a "$LOG"
python3 /root/train_v6.py --model /root/merge/v26 \
  --train /root/datasets/$DS/train.jsonl \
  --val /root/datasets/$DS/val.jsonl \
  --out "$OUT" --max-len 2560 --no-4bit \
  --epochs 1 --bs 1 --accum 4 --lr 1e-5 \
  --lora-r 16 --lora-alpha 32 \
  >>"$LOG" 2>&1 || fail training
[ -f "$OUT/adapter_model.safetensors" ] || fail "no adapter"
grep -a "METRICS\|train_loss" "$LOG" | tail -2 | cut -c1-260 | tee -a "$LOG"

echo "=== 2. merge into $MERGED ===" | tee -a "$LOG"
BASE_DIR=/root/merge/v26 ADAPTER_DIR="$OUT" OUT_DIR="$MERGED" \
  python3 /root/merge_lora.py >>"$LOG" 2>&1 || fail merge
[ -f "$MERGED/config.json" ] || fail "merged config missing"

echo "=== 3. stage softmax checkpoint ===" | tee -a "$LOG"
rm -rf "$MERGED-sm"; mkdir -p "$MERGED-sm"
for f in "$MERGED"/*; do
  b=$(basename "$f")
  [ "$b" = "config.json" ] && continue
  ln -s "$f" "$MERGED-sm/$b"
done
python3 - "$MERGED/config.json" "$MERGED-sm/config.json" >>"$LOG" 2>&1 <<'PY'
import json, sys
c = json.load(open(sys.argv[1]))
c.pop("scoring_func", None)
json.dump(c, open(sys.argv[2], "w"), indent=2)
print("staged config scoring_func:", "scoring_func" in c)
PY
[ $? -eq 0 ] || fail "config stage"

echo "=== 4. convert + quantize ===" | tee -a "$LOG"
cd /root/llama.cpp || fail "no llama.cpp"
rm -f /root/merge/${OUTNAME}-f16.gguf /root/merge/${OUTNAME}-Q4_K_M.gguf
python3 convert_hf_to_gguf.py "$MERGED-sm" \
  --outfile /root/merge/${OUTNAME}-f16.gguf --outtype f16 >>"$LOG" 2>&1 || fail convert
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/${OUTNAME}-f16.gguf /root/merge/${OUTNAME}-Q4_K_M.gguf Q4_K_M 32 \
  >>"$LOG" 2>&1 || fail quantize
rm -f /root/merge/${OUTNAME}-f16.gguf

echo "=== 4b. start ollama ===" | tee -a "$LOG"
systemctl start ollama || fail "ollama start"
sleep 12
ollama list | head -2 | tee -a "$LOG"

echo "=== 5. tag with champion sampling ===" | tee -a "$LOG"
{
  echo "FROM /root/merge/${OUTNAME}-Q4_K_M.gguf"
  echo "RENDERER glm-4.7"
  echo "PARSER glm-4.7"
  echo "PARAMETER num_ctx 73728"
  echo "PARAMETER temperature 0.25"
  echo "PARAMETER top_p 0.9"
  echo "PARAMETER min_p 0.02"
  echo "PARAMETER repeat_penalty 1.05"
} > /root/Modelfile-${OUTNAME}
ollama create "$TAG" -f /root/Modelfile-${OUTNAME} >>"$LOG" 2>&1 || fail "ollama create"
ollama list | grep -a "$OUTNAME" >>"$LOG"
tail -1 "$LOG"

if [ "${SKIP_BENCH:-0}" = "1" ]; then
  echo "=== 6. bench skipped (SKIP_BENCH=1) ===" | tee -a "$LOG"
else
  echo "=== 6. frozen bench ===" | tee -a "$LOG"
  python3 /root/bench_frozen.py --models "$TAG" --runs 3 --num-predict 1024 \
    --outdir /root/evidence/frozen1024 >>"$LOG" 2>&1 || fail bench
  grep -aE "^  [0-9R]|model  " "$LOG" | tail -3 | cut -c1-100 | tee -a "$LOG"
fi

echo "ROUND ${OUTNAME} OK" | tee -a "$LOG"
touch /root/${OUTNAME}.done
