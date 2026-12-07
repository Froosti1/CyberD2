#!/bin/bash
# Слияние адаптера v50 с базой, GGUF Q4_K_M, регистрация тега и whitelist панели.
# CPU-only: GPU не трогает. ollama поднимается после квантования.
set -u
LOG=/root/v50_quant.log
: > "$LOG"
fail() { echo "FAIL: $*" | tee -a "$LOG"; exit 1; }

test -f /root/v50.done || fail "нет /root/v50.done"
mkdir -p /root/merge
test -d /root/train/v50-lora || fail "нет адаптера v50"
rm -f /root/merge/v50-f16.gguf /root/merge/v50-Q4_K_M.gguf

cd /root/llama.cpp || fail "no llama.cpp"
BASE_DIR=/root/hf/GLM-4.7-Flash ADAPTER_DIR=/root/train/v50-lora \
  OUT_DIR=/root/merge/v50 python3 /root/merge_lora.py >>"$LOG" 2>&1 || fail merge

python3 convert_hf_to_gguf.py /root/merge/v50 \
  --outfile /root/merge/v50-f16.gguf --outtype f16 >>"$LOG" 2>&1 || fail convert

LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v50-f16.gguf /root/merge/v50-Q4_K_M.gguf Q4_K_M 32 >>"$LOG" 2>&1 || fail quantize
rm -f /root/merge/v50-f16.gguf

systemctl start ollama || fail ollama_start
for _ in $(seq 1 30); do
  ollama list >/dev/null 2>&1 && break
  sleep 2
done

cat > /root/Modelfile-v50 <<'EOF'
FROM /root/merge/v50-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v50 -f /root/Modelfile-v50 >>"$LOG" 2>&1 || fail tag
ollama list | grep -a v50 >>"$LOG"
python3 /root/add_model_v50.py >>"$LOG" 2>&1 || fail whitelist
systemctl start llm-shim-ollama || fail shim_start
ls -la /root/merge/v50-Q4_K_M.gguf >>"$LOG"
touch /root/v50_quant.done
echo V50_QUANT_OK | tee -a "$LOG"
