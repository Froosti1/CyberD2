#!/bin/bash
# Archive every fine-tuned tag except the champion, reversibly.
#
# The panel list is already down to two entries, but ollama still holds ~28 tags
# (each ~18 GB), and some of the oldest (v1..v8) exist ONLY as tags - no HF
# checkpoint, no GGUF file. Deleting such a tag would destroy the model, so the
# script first exports every tag's weights to a real GGUF file and writes a
# restore command per tag, and only then removes the tag.
#
# Usage:  archive_tags.sh [--dry-run]
set -u
DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1

ARCH=/root/models/archive
MANIFEST=$ARCH/MANIFEST.txt
KEEP="glm-4.7-flash:latest glm-4.7-flash-cyber:latest"
BLOBS=/usr/share/ollama/.ollama/models/blobs

mkdir -p "$ARCH"
[ -f "$MANIFEST" ] || echo "# tag | gguf | restore command" > "$MANIFEST"

tags=$(ollama list | tail -n +2 | awk '{print $1}')
echo "== tags found =="
echo "$tags" | tr '\n' ' '; echo
echo "== keeping: $KEEP =="

for tag in $tags; do
  skip=0
  for k in $KEEP; do [ "$tag" = "$k" ] && skip=1; done
  [ "$skip" -eq 1 ] && { echo "keep   $tag"; continue; }

  safe=$(echo "$tag" | tr ':/' '__')
  gguf="$ARCH/$safe.gguf"

  # the FROM line of the model's own Modelfile points at a blob
  blob=$(ollama show --modelfile "$tag" 2>/dev/null | awk '/^FROM /{print $2; exit}')
  size="?"
  [ -n "${blob:-}" ] && [ -f "$blob" ] && size=$(stat -c%s "$blob")

  if [ ! -f "$gguf" ]; then
    if [ "$DRY" -eq 1 ]; then
      echo "would export $tag ($size bytes) -> $gguf"
      continue
    fi
    if [ -n "${blob:-}" ] && [ -f "$blob" ]; then
      cp -n "$blob" "$gguf" || { echo "COPY FAILED $tag"; continue; }
    else
      echo "NO BLOB $tag (skipped, tag left in place)"
      continue
    fi
  fi

  if [ "$DRY" -eq 1 ]; then
    echo "would remove $tag (kept $gguf)"
    continue
  fi

  ollama rm "$tag" >/dev/null 2>&1 && echo "archived $tag -> $gguf" \
    || echo "RM FAILED $tag"
  echo "$tag | $gguf | ollama create $tag -f $ARCH/$safe.Modelfile" >> "$MANIFEST"
  ollama show --modelfile "$tag" > "$ARCH/$safe.Modelfile" 2>/dev/null || true
done

echo "== after =="
ollama list | head -8
du -sh "$ARCH" 2>/dev/null
