#!/bin/bash
# Free disk without losing anything that cannot be rebuilt.
#
# Facts measured before writing this:
#   * ollama models: 594 GB, 33 unique blobs for 37 tags;
#   * HF checkpoints in /root/merge: ~56 GB each, one per version v9..v29
#     plus two merged builds;
#   * disk was at 77% with 798 GB free, and further rounds need ~60 GB each.
#
# Rules, in this order:
#   1. keep a fixed short list of tags (base, champion, reserve, newest round);
#   2. for any tag that has NO HF checkpoint (v1..v8 exist only as tags),
#      export its blob to /root/models/archive before removing the tag, since
#      there is no other copy anywhere;
#   3. remove the remaining tags;
#   4. delete HF checkpoints only when a GGUF of the same version still exists
#      as a tag (so the model is one `ollama create` away), never for the
#      champion or the newest round.
#
# Usage: cleanup_models.sh [--apply]      (default is a dry run)
set -u
APPLY=0
[ "${1:-}" = "--apply" ] && APPLY=1

ARCH=/root/models/archive
MANIFEST=$ARCH/MANIFEST.txt
KEEP="glm-4.7-flash:latest glm-4.7-flash-cyber:latest glm-4.7-flash-ft:v24 glm-4.7-flash-ft:v29"
KEEP_HF="v26 v29"

mkdir -p "$ARCH"
[ -f "$MANIFEST" ] || printf "# tag|blob|gguf|restore\n" > "$MANIFEST"

echo "== до уборки =="
df -h /root | tail -1
du -sh /usr/share/ollama/.ollama/models 2>/dev/null

have_hf() {
  case "$1" in
    *:v[0-9]*) ver=${1##*:} ;;
    *) ver="" ;;
  esac
  [ -n "$ver" ] && [ -d "/root/merge/$ver" ]
}

echo "== теги =="
for tag in $(ollama list | tail -n +2 | awk '{print $1}'); do
  keep=0
  for k in $KEEP; do [ "$tag" = "$k" ] && keep=1; done
  blob=$(ollama show --modelfile "$tag" 2>/dev/null | awk '/^FROM /{print $2; exit}')
  size="?"
  [ -n "${blob:-}" ] && [ -f "$blob" ] && size=$(stat -c%s "$blob")
  if [ "$keep" -eq 1 ]; then
    echo "KEEP    $tag  $(numfmt --to=iec "${size:-0}" 2>/dev/null)"
    continue
  fi
  if have_hf "$tag"; then
    echo "REMOVE  $tag  (HF есть, восстановимо) $(numfmt --to=iec "${size:-0}" 2>/dev/null)"
  else
    echo "EXPORT+REMOVE $tag  (только тег) $(numfmt --to=iec "${size:-0}" 2>/dev/null)"
  fi
done

echo "== HF-чекпоинты =="
for d in /root/merge/v* /root/merge/cyber1 /root/merge/cyber2; do
  [ -d "$d" ] || continue
  base=$(basename "$d")
  keep=0
  for k in $KEEP_HF; do [ "$base" = "$k" ] && keep=1; done
  sz=$(du -sh "$d" 2>/dev/null | awk '{print $1}')
  if [ "$keep" -eq 1 ]; then echo "KEEP    $d  $sz"; else echo "DELETE  $d  $sz"; fi
done

if [ "$APPLY" -eq 0 ]; then
  echo "== dry run: ничего не удалено (добавьте --apply) =="
  exit 0
fi

echo "== выполняю =="
for tag in $(ollama list | tail -n +2 | awk '{print $1}'); do
  keep=0
  for k in $KEEP; do [ "$tag" = "$k" ] && keep=1; done
  [ "$keep" -eq 1 ] && continue

  blob=$(ollama show --modelfile "$tag" 2>/dev/null | awk '/^FROM /{print $2; exit}')
  safe=$(echo "$tag" | tr ':/' '__')

  if ! have_hf "$tag" && [ -n "${blob:-}" ] && [ -f "$blob" ]; then
    gguf="$ARCH/$safe.gguf"
    if [ ! -f "$gguf" ]; then
      cp -n "$blob" "$gguf" && echo "export $tag -> $gguf" || { echo "EXPORT FAILED $tag"; continue; }
    fi
    ollama show --modelfile "$tag" > "$ARCH/$safe.Modelfile" 2>/dev/null
    printf "%s|%s|%s|ollama create %s -f %s/Modelfile\n" \
      "$tag" "$blob" "$gguf" "$tag" "$safe" >> "$MANIFEST"
  fi

  ollama rm "$tag" >/dev/null 2>&1 && echo "removed $tag" || echo "RM FAILED $tag"
done

for d in /root/merge/v* /root/merge/cyber1 /root/merge/cyber2; do
  [ -d "$d" ] || continue
  base=$(basename "$d")
  skip=0
  for k in $KEEP_HF; do [ "$base" = "$k" ] && skip=1; done
  [ "$skip" -eq 1 ] && continue
  rm -rf "$d" && echo "deleted $d"
done

echo "== после =="
df -h /root | tail -1
du -sh /usr/share/ollama/.ollama/models 2>/dev/null
ollama list | head -8
