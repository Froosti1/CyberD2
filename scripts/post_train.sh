#!/bin/bash
# После обучения: базовый замер, конвертация адаптера в GGUF, импорт в Ollama, замер FT.
set -u
LOG=/root/post-train.log
exec >"$LOG" 2>&1
set -x

cd /root/llama.cpp

echo "=== EVAL BASE $(date -Is)"
python3 /root/eval_protocol.py glm-4.7-flash:latest /root/eval-base.json

echo "=== CONVERT $(date -Is)"
python3 convert_lora_to_gguf.py --base /root/hf/GLM-4.7-Flash \
  --outfile /root/train/adapter.gguf --outtype f16 /root/train/glm47flash-lora
rc=$?; echo "CONV_RC=$rc"; ls -l /root/train/adapter.gguf 2>/dev/null

if [ "$rc" -eq 0 ]; then
  cat > /root/train/Modelfile <<'EOF'
FROM glm-4.7-flash:latest
ADAPTER /root/train/adapter.gguf
PARAMETER num_ctx 73728
PARAMETER temperature 0.3
PARAMETER top_p 0.9
EOF
  ollama create glm-4.7-flash-ft:latest -f /root/train/Modelfile
  echo "CREATE_RC=$?"
  ollama list | grep -i ft
  echo "=== EVAL FT $(date -Is)"
  python3 /root/eval_protocol.py glm-4.7-flash-ft:latest /root/eval-ft.json
fi
echo "=== POST END $(date -Is)"
touch /root/post.done
