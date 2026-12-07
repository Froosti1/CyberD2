#!/bin/bash
# Download GLM-5.3-Flash UD-IQ2_XXS shards. llama.cpp loads the first shard and finds the rest.
set -u
exec >> /root/dl-glm53.log 2>&1
echo "=== DL START $(date -Is)"

DEST=/root/models/glm53flash
mkdir -p "$DEST"
B="https://huggingface.co/unsloth/GLM-5.3-Flash-GGUF/resolve/main/UD-IQ2_XXS"

FILES="GLM-5.3-Flash-UD-IQ2_XXS-00001-of-00004.gguf \
GLM-5.3-Flash-UD-IQ2_XXS-00002-of-00004.gguf \
GLM-5.3-Flash-UD-IQ2_XXS-00003-of-00004.gguf \
GLM-5.3-Flash-UD-IQ2_XXS-00004-of-00004.gguf"

for f in $FILES; do
  echo "--- $f"
  aria2c -x16 -s16 -k 1M --file-allocation=none --console-log-level=warn \
         --summary-interval=30 --max-tries=10 --retry-wait=5 --timeout=60 \
         -d "$DEST" -o "$f" "$B/$f"
  echo "rc=$?"
done

echo "--- result"
ls -lh "$DEST"
du -sh "$DEST"
df -h / | tail -1

echo "=== DL DONE $(date -Is)"
touch /root/dl-glm53.done
