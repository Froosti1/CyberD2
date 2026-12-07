#!/bin/bash
# Same v31 weights, but softmax gating and the old sampling - i.e. exactly the
# inference settings of the v26 champion (:latest), so the ONLY difference left
# is that the routed experts were trained.
#
#   :latest = v26 weights, softmax, old sampling      -> 16/20
#   :sg     = v26 weights, sigmoid, recommended       -> 12/20
#   v31     = expert LoRA, sigmoid, recommended       -> 15/20
#   v31sm   = expert LoRA, softmax, old sampling       -> this run
set -u
LOG=/root/v31sm.log
SRC=/root/merge/v31
D=/root/merge/v31sm
: > "$LOG"
fail() { echo "FAIL: $*" | tee -a "$LOG"; touch /root/v31sm.fail; exit 1; }

echo "=== 1. staging symlinks without scoring_func ===" | tee -a "$LOG"
rm -rf "$D"; mkdir -p "$D" || fail "mkdir"
for f in "$SRC"/*; do
  b=$(basename "$f")
  [ "$b" = "config.json" ] && continue
  ln -s "$f" "$D/$b"
done
python3 - "$SRC/config.json" "$D/config.json" >>"$LOG" 2>&1 <<'PY'
import json, sys
c = json.load(open(sys.argv[1]))
c.pop("scoring_func", None)
json.dump(c, open(sys.argv[2], "w"), indent=2)
print("scoring_func removed ->", "scoring_func" in c)
PY
[ $? -eq 0 ] || fail "config copy"

echo "=== 2. convert + verify softmax ===" | tee -a "$LOG"
cd /root/llama.cpp || fail "no llama.cpp"
rm -f /root/merge/v31sm-f16.gguf /root/merge/v31sm-Q4_K_M.gguf
python3 convert_hf_to_gguf.py "$D" --outfile /root/merge/v31sm-f16.gguf --outtype f16 >>"$LOG" 2>&1 || fail "convert"

python3 - >>"$LOG" 2>&1 <<'PY'
import sys
from gguf import GGUFReader
r = GGUFReader("/root/merge/v31sm-f16.gguf")
found = {}
for key, field in r.fields.items():
    if "gating" in key or "scoring" in key or key == "general.architecture":
        try:
            found[key] = field.contents()
        except Exception:
            found[key] = "?"
print("GGUF metadata:", found)
if any("gating" in k for k in found):
    print("ERROR: gating function still present, softmax expected")
    sys.exit(1)
PY
[ $? -eq 0 ] || fail "gating still present"

echo "=== 3. quantize + tag ===" | tee -a "$LOG"
LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v31sm-f16.gguf /root/merge/v31sm-Q4_K_M.gguf Q4_K_M 32 >>"$LOG" 2>&1 || fail "quantize"
rm -f /root/merge/v31sm-f16.gguf

{
  echo "FROM /root/merge/v31sm-Q4_K_M.gguf"
  echo "RENDERER glm-4.7"
  echo "PARSER glm-4.7"
  echo "PARAMETER num_ctx 73728"
  echo "PARAMETER temperature 0.25"
  echo "PARAMETER top_p 0.9"
  echo "PARAMETER min_p 0.02"
  echo "PARAMETER repeat_penalty 1.05"
} > /root/Modelfile-v31sm
ollama create glm-4.7-flash-ft:v31sm -f /root/Modelfile-v31sm >>"$LOG" 2>&1 || fail "create"
ollama list | grep -a v31sm | tee -a "$LOG"

echo "=== 4. bench ===" | tee -a "$LOG"
python3 /root/bench_frozen.py --models glm-4.7-flash-ft:v31sm --runs 3 \
  --num-predict 1024 --outdir /root/evidence/frozen1024 >>"$LOG" 2>&1 || fail "bench"

echo "V31SM OK" | tee -a "$LOG"
touch /root/v31sm.done
