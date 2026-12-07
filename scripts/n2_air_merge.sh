#!/bin/bash
# Merge the two GGUF shards into one file, then register it with ollama (its runner has CUDA).
set -u
export DEBIAN_FRONTEND=noninteractive
exec >> /root/air-merge.log 2>&1
echo "=== MERGE START $(date -Is)"

DIR=/root/models/glm45air
MERGED=/root/models/GLM-4.5-Air-Q4_K_M.gguf

echo "--- stop cpu server"
pkill -f "llama-server.*glm45air" 2>/dev/null
sleep 2

echo "--- build gguf-split (CPU only, small)"
if [ ! -x /root/llama.cpp/build/bin/llama-gguf-split ]; then
  command -v cmake >/dev/null 2>&1 || apt-get install -y --no-install-recommends cmake 2>&1 | tail -3
  command -v g++ >/dev/null 2>&1 || apt-get install -y --no-install-recommends g++ 2>&1 | tail -3
  rm -rf /root/llama.cpp
  git clone --depth 1 https://github.com/ggml-org/llama.cpp /root/llama.cpp 2>&1 | tail -3
  cd /root/llama.cpp
  cmake -B build -DGGML_CUDA=OFF -DLLAMA_CURL=OFF -DGGML_NATIVE=ON 2>&1 | tail -5
  cmake --build build --target llama-gguf-split -j 24 2>&1 | tail -8
fi
ls -l /root/llama.cpp/build/bin/llama-gguf-split 2>/dev/null || { echo "BUILD FAILED"; exit 1; }

echo "--- merge"
/root/llama.cpp/build/bin/llama-gguf-split --merge \
  "$DIR/GLM-4.5-Air-Q4_K_M-00001-of-00002.gguf" "$MERGED" 2>&1 | tail -6
echo "merge_rc=$?"
ls -lh "$MERGED" 2>/dev/null

echo "--- ollama create"
cat > /root/Modelfile.air <<'EOF'
FROM /root/models/GLM-4.5-Air-Q4_K_M.gguf
PARAMETER num_ctx 32768
PARAMETER temperature 0.2
EOF
ollama create glm-4.5-air:q4km -f /root/Modelfile.air 2>&1 | tail -8
echo "create_rc=$?"
ollama list

echo "=== MERGE DONE $(date -Is)"
touch /root/air-merge.done
