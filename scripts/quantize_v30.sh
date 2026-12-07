#!/bin/bash
# Finish v30: the r17 training completed (LoRA + merged weights saved), but the
# quantization was killed mid-write, so the GGUF is a 13.6 GB fragment and no
# tag exists. This converts the saved /root/merge/v30 and registers the tag.
# CPU-only work; runs next to other CPU jobs without touching the GPUs.
set -u
LOG=/root/v30_quant.log
: > "$LOG"
fail() { echo "FAIL: $*" | tee -a "$LOG"; exit 1; }

cd /root/llama.cpp || fail "no llama.cpp"
rm -f /root/merge/v30-f16.gguf /root/merge/v30-Q4_K_M.gguf

python3 convert_hf_to_gguf.py /root/merge/v30 \
  --outfile /root/merge/v30-f16.gguf --outtype f16 >>"$LOG" 2>&1 || fail convert

LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v30-f16.gguf /root/merge/v30-Q4_K_M.gguf Q4_K_M 32 >>"$LOG" 2>&1 || fail quantize
rm -f /root/merge/v30-f16.gguf

[ -f /root/Modelfile-v30 ] || cat > /root/Modelfile-v30 <<'EOF'
FROM /root/merge/v30-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v30 -f /root/Modelfile-v30 >>"$LOG" 2>&1 || fail tag
ollama list | grep -a v30 >>"$LOG"
touch /root/v30.done
echo V30_QUANT_OK | tee -a "$LOG"
