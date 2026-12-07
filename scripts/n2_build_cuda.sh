#!/bin/bash
# Build llama.cpp from master with CUDA (arch 89 = RTX 4090). Master carries LLM_ARCH_GLM5_NEXT.
set -u
export DEBIAN_FRONTEND=noninteractive
exec >> /root/build-cuda.log 2>&1
echo "=== BUILD START $(date -Is)"

echo "--- toolchain"
for t in cmake g++ nvcc; do printf "%-8s " "$t"; command -v $t || echo MISSING; done
if ! command -v nvcc >/dev/null 2>&1; then
  echo "--- installing cuda toolkit"
  apt-get install -y --no-install-recommends nvidia-cuda-toolkit 2>&1 | tail -6
  command -v nvcc && nvcc --version | tail -2
fi
command -v cmake >/dev/null 2>&1 || apt-get install -y --no-install-recommends cmake

echo "--- source"
rm -rf /root/llama-src
git clone --depth 1 https://github.com/ggml-org/llama.cpp /root/llama-src 2>&1 | tail -3
cd /root/llama-src || exit 1
echo "HEAD=$(git log --oneline -1)"
echo "--- arch present?"
grep -c "LLM_ARCH_GLM5_NEXT" src/llama-arch.cpp
ls -l src/models/glm5-next.cpp 2>/dev/null

echo "--- configure (CUDA)"
cmake -B build \
  -DGGML_CUDA=ON \
  -DCMAKE_CUDA_ARCHITECTURES=89 \
  -DLLAMA_CURL=OFF \
  -DGGML_NATIVE=ON \
  -DCMAKE_BUILD_TYPE=Release 2>&1 | tail -8

echo "--- build (this takes a while)"
cmake --build build --target llama-server llama-cli llama-bench -j 20 2>&1 | tail -20
echo "build_rc=$?"

echo "--- result"
ls -lh build/bin/llama-server build/bin/llama-cli build/bin/llama-bench 2>/dev/null
./build/bin/llama-server --version 2>&1 | head -3
echo "--- gpu offload support"
./build/bin/llama-server --list-devices 2>&1 | head -8

echo "=== BUILD DONE $(date -Is)"
touch /root/build-cuda.done
