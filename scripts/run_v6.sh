#!/bin/bash
# Round 18 - the first run that trains the routed experts.
#
# Everything except LoRA placement is identical to the sft rounds that produced
# v24/v26: same base (merged v26), same data (sft17, 358 train / 20 val), same
# masking, same optimizer, same schedule. Only TRAIN_EXPERTS=1 differs, so any
# change in behaviour is attributable to the experts now being adapted.
set -u
LOG=/root/v6_train.log
OUT=/root/train/sft18-lora
MERGED=/root/merge/v31
: > "$LOG"

fail() { echo "FAIL: $*" | tee -a "$LOG"; touch /root/v6.fail; exit 1; }

echo "=== 0. free the GPUs ===" | tee -a "$LOG"
for m in $(ollama ps | tail -n +2 | awk '{print $1}'); do ollama stop "$m" 2>/dev/null; done
sleep 6
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader | tee -a "$LOG"

export TRAIN_EXPERTS=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=8
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES=0,1,2,3

train() {  # $1 = lora r, $2 = lora alpha
  python3 /root/train_v6.py --model /root/merge/v26 \
    --train /root/datasets/sft17/train.jsonl \
    --val /root/datasets/sft17/val.jsonl \
    --out "$OUT" --max-len 3072 --no-4bit \
    --epochs 1 --bs 1 --accum 4 --lr 1e-5 \
    --lora-r "$1" --lora-alpha "$2" >>"$LOG" 2>&1
  return $?
}

echo "=== 1. training (r=32) ===" | tee -a "$LOG"
train 32 64
if [ ! -f "$OUT/adapter_model.safetensors" ]; then
  if grep -qai "out of memory" "$LOG"; then
    echo "=== 1b. OOM - retry with r=16 ===" | tee -a "$LOG"
    rm -rf "$OUT"
    train 16 32
  fi
fi
[ -f "$OUT/adapter_model.safetensors" ] || fail "adapter not produced"
grep -a "lora targets resolved" "$LOG" | tail -1 | cut -c1-300 | tee -a "$LOG"
grep -a "train_runtime\|train_loss" "$LOG" | tail -2 | tee -a "$LOG"

echo "=== 2. merge into $MERGED ===" | tee -a "$LOG"
BASE_DIR=/root/merge/v26 ADAPTER_DIR="$OUT" OUT_DIR="$MERGED" \
  python3 /root/merge_lora.py >>"$LOG" 2>&1 || fail "merge"
[ -f "$MERGED/config.json" ] || fail "merged config missing"

# the converter writes expert_gating_func only when scoring_func is present
python3 - "$MERGED/config.json" >>"$LOG" 2>&1 <<'PY'
import json, sys
p = sys.argv[1]
c = json.load(open(p))
if "scoring_func" not in c:
    c["scoring_func"] = "sigmoid"
    json.dump(c, open(p, "w"), indent=2)
    print("scoring_func added -> sigmoid")
else:
    print("scoring_func present:", c["scoring_func"])
PY
[ $? -eq 0 ] || fail "config patch failed"
tail -1 "$LOG"

echo "=== 3. convert + quantize ===" | tee -a "$LOG"
cd /root/llama.cpp || fail "no llama.cpp"
rm -f "$MERGED-f16.gguf" "$MERGED-Q4_K_M.gguf"
python3 convert_hf_to_gguf.py "$MERGED" --outfile "$MERGED-f16.gguf" --outtype f16 >>"$LOG" 2>&1 || fail "convert"

python3 - "$MERGED-f16.gguf" >>"$LOG" 2>&1 <<'PY'
import sys
from gguf import GGUFReader
r = GGUFReader(sys.argv[1])
found = {}
for key, field in r.fields.items():
    if "gating" in key or "scoring" in key or key == "general.architecture":
        try:
            found[key] = field.contents()
        except Exception:
            found[key] = "?"
print("GGUF metadata:", found)
if not any("gating" in k for k in found):
    print("ERROR: expert_gating_func missing")
    sys.exit(1)
PY
[ $? -eq 0 ] || fail "gating func missing in gguf"
tail -2 "$LOG"

LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  "$MERGED-f16.gguf" "$MERGED-Q4_K_M.gguf" Q4_K_M 32 >>"$LOG" 2>&1 || fail "quantize"
rm -f "$MERGED-f16.gguf"

echo "=== 4. register the tag ===" | tee -a "$LOG"
{
  echo "FROM $MERGED-Q4_K_M.gguf"
  echo "RENDERER glm-4.7"
  echo "PARSER glm-4.7"
  echo "PARAMETER num_ctx 73728"
  echo "PARAMETER temperature 0.7"
  echo "PARAMETER top_p 1.0"
  echo "PARAMETER min_p 0.01"
  echo "PARAMETER repeat_penalty 1.0"
} > /root/Modelfile-v31
ollama create glm-4.7-flash-ft:v31 -f /root/Modelfile-v31 >>"$LOG" 2>&1 || fail "ollama create"
ollama list | grep -a "v31" | tee -a "$LOG"

echo "=== 5. measure with the frozen bench ===" | tee -a "$LOG"
python3 /root/bench_frozen.py --models glm-4.7-flash-ft:v31 --runs 3 \
  --outdir /root/evidence/frozen1024 >>"$LOG" 2>&1 || fail "bench"

echo "ROUND18 OK" | tee -a "$LOG"
touch /root/v6.done
