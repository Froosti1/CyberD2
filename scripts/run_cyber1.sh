#!/bin/bash
# Build one consolidated model from the TIES merge: GGUF -> Q4_K_M -> ollama tag
set -u
LOG=/root/cyber1.log
exec >"$LOG" 2>&1
set -x

cd /root/llama.cpp || exit 1
rm -f /root/merge/cyber1-f16.gguf /root/merge/cyber1-Q4_K_M.gguf /root/cyber1.done /root/cyber1.fail

python3 convert_hf_to_gguf.py /root/merge/cyber1 \
  --outfile /root/merge/cyber1-f16.gguf --outtype f16 \
  || { touch /root/cyber1.fail; exit 1; }

LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  /root/merge/cyber1-f16.gguf /root/merge/cyber1-Q4_K_M.gguf Q4_K_M 32 \
  || { touch /root/cyber1.fail; exit 1; }
rm -f /root/merge/cyber1-f16.gguf

cat > /root/Modelfile-cyber1 <<'EOF'
FROM /root/merge/cyber1-Q4_K_M.gguf
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.25
PARAMETER top_p 0.9
PARAMETER min_p 0.02
PARAMETER repeat_penalty 1.05
EOF

ollama create glm-4.7-flash-cyber:latest -f /root/Modelfile-cyber1 \
  || { touch /root/cyber1.fail; exit 1; }

touch /root/cyber1.done
echo CYBER1 OK
