#!/bin/bash
# Сборка GGUF для v49: конвертация merged -> f16 -> Q4_K_M -> тег ollama.
# CPU-only: GPU не трогает. Тег регистрируется через ollama create, поэтому
# сервис ollama должен быть запущен (на старте он VRAM не занимает).
set -u
LOG=/root/v49_quant.log
: > "$LOG"
fail() { echo "FAIL: $*" | tee -a "$LOG"; exit 1; }

cd /root/llama.cpp || fail "no llama.cpp"
rm -f /root/merge/v49-f16.gguf /root/merge/v49-Q4_K_M.gguf

python3 convert_hf_to_gguf.py /root/merge/v49 \
  --outfile /root/merge/v49-f16.gguf --outtype f16 >>"$LOG" 2>&1 || fail convert

LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/v49-f16.gguf /root/merge/v49-Q4_K_M.gguf Q4_K_M 32 >>"$LOG" 2>&1 || fail quantize
rm -f /root/merge/v49-f16.gguf

systemctl start ollama || fail ollama_start
for _ in $(seq 1 30); do
  ollama list >/dev/null 2>&1 && break
  sleep 2
done

cat > /root/Modelfile-v49 <<'EOF'
FROM /root/merge/v49-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-ft:v49 -f /root/Modelfile-v49 >>"$LOG" 2>&1 || fail tag
ollama list | grep -a v49 >>"$LOG"
ls -la /root/merge/v49-Q4_K_M.gguf >>"$LOG"
touch /root/v49_quant.done
echo V49_QUANT_OK | tee -a "$LOG"
