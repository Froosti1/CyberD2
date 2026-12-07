#!/bin/bash
# Оставляет только v26 и v42 (+ их GGUF). Остальное в /root/merge удаляет.
set -u
LOG=/root/merge_cleanup.log
: > "$LOG"
echo "START $(date -u) size=$(du -sh /root/merge 2>/dev/null | cut -f1)" | tee -a "$LOG"
cd /root/merge || exit 1
for item in *; do
  case "$item" in
    v26|v42|v26-Q4_K_M.gguf|v42-Q4_K_M.gguf|merge.done) continue ;;
  esac
  rm -rf -- "$item" && echo "removed $item" >> "$LOG"
done
echo "END $(date -u) size=$(du -sh /root/merge 2>/dev/null | cut -f1)" | tee -a "$LOG"
df -h / | tail -1 | tee -a "$LOG"
