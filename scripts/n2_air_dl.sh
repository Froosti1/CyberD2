#!/bin/bash
# Download GLM-4.5-Air Q4_K_M shards; llama.cpp loads -00001-of-00002 directly, so no merge is needed.
set -u
exec >> /root/air-dl.log 2>&1
echo "=== AIR DL START $(date -Is)"

DEST=/root/models/glm45air
mkdir -p "$DEST"
B="https://huggingface.co/unsloth/GLM-4.5-Air-GGUF/resolve/main/Q4_K_M"

for f in GLM-4.5-Air-Q4_K_M-00001-of-00002.gguf GLM-4.5-Air-Q4_K_M-00002-of-00002.gguf; do
  echo "--- $f"
  aria2c -x16 -s16 -k 1M --file-allocation=none --console-log-level=warn \
         --summary-interval=30 --max-tries=8 --retry-wait=5 \
         -d "$DEST" -o "$f" "$B/$f"
  echo "rc_$f=$?"
done

echo "--- files"
ls -lh "$DEST"
du -sh "$DEST"
sha256sum "$DEST"/*.gguf > "$DEST/SHA256SUMS" 2>/dev/null
cat "$DEST/SHA256SUMS"

echo "=== AIR DL DONE $(date -Is)"
touch /root/air-dl.done
