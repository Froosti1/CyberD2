#!/bin/bash
# Build an ollama tag from a merged HF checkpoint.
# Usage: run_merge_build.sh <name> <tag>     e.g. cyber2 glm-4.7-flash-cyber2:latest
set -u
NAME="${1:?name}"
TAG="${2:?tag}"
DIR="/root/merge/$NAME"
LOG="/root/$NAME.log"

exec >"$LOG" 2>&1
set -x

cd /root/llama.cpp || exit 1
rm -f "$DIR-f16.gguf" "$DIR-Q4_K_M.gguf" "/root/$NAME.done" "/root/$NAME.fail"

python3 convert_hf_to_gguf.py "$DIR" --outfile "$DIR-f16.gguf" --outtype f16 \
  || { touch "/root/$NAME.fail"; exit 1; }

LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  "$DIR-f16.gguf" "$DIR-Q4_K_M.gguf" Q4_K_M 32 || { touch "/root/$NAME.fail"; exit 1; }
rm -f "$DIR-f16.gguf"

{
  echo "FROM $DIR-Q4_K_M.gguf"
  echo "RENDERER glm-4.7"
  echo "PARSER glm-4.7"
  echo "PARAMETER num_ctx 73728"
  echo "PARAMETER temperature 0.25"
  echo "PARAMETER top_p 0.9"
  echo "PARAMETER min_p 0.02"
  echo "PARAMETER repeat_penalty 1.05"
} > "/root/Modelfile-$NAME"

ollama create "$TAG" -f "/root/Modelfile-$NAME" || { touch "/root/$NAME.fail"; exit 1; }
touch "/root/$NAME.done"
echo "$NAME OK"
