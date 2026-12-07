#!/bin/bash
# Free disk by deleting HF checkpoints, keeping every version usable as a tag.
#
# Measured before writing: ollama holds 594 GB in 37 tags (33 unique blobs);
# /root/merge holds ~56 GB per version, 23 directories, ~1.3 TB total.
#
# Key insight: deleting a tag destroys that model (a GGUF cannot be turned back
# into HF weights), but deleting the HF checkpoint only costs the ability to
# *train further* from that version - the tag still runs. Since every version
# except v26 scored worse than v26 on the frozen instrument, the ability to
# train from them is not worth 56 GB each.
#
# Kept as HF: v26 (the base every future round starts from) and v24 (reserve).
# Kept as tags: everything, so nothing becomes unrunnable.
#
# Usage: cleanup_hf.sh [--apply]
set -u
APPLY=0
[ "${1:-}" = "--apply" ] && APPLY=1
KEEP_HF="v26 v24"

echo "== до =="; df -h /root | tail -1

freed=0
for d in /root/merge/*; do
  [ -d "$d" ] || continue
  base=$(basename "$d")
  keep=0
  for k in $KEEP_HF; do [ "$base" = "$k" ] && keep=1; done
  sz=$(du -sm "$d" 2>/dev/null | awk '{print $1}')
  if [ "$keep" -eq 1 ]; then
    echo "KEEP   $base  ${sz} MB"
  else
    echo "DELETE $base  ${sz} MB"
    if [ "$APPLY" -eq 1 ]; then
      rm -rf "$d" && freed=$((freed + sz))
    else
      freed=$((freed + sz))
    fi
  fi
done

echo "== освобождается: $((freed/1024)) GB =="
if [ "$APPLY" -eq 0 ]; then echo "dry run: ничего не удалено (--apply)"; exit 0; fi
echo "== после =="; df -h /root | tail -1
echo "== версии остались доступны как теги =="
ollama list | tail -n +2 | wc -l
