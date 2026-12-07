#!/bin/bash
# Нарезка GGUF на части для GitHub Release (лимит 2 ГБ на файл).
#
#   pack_model_release.sh [путь-к-gguf] [каталог-вывода]
#
# По умолчанию: /root/merge/v50-Q4_K_M.gguf → ./release/
set -euo pipefail

GGUF="${1:-/root/merge/v50-Q4_K_M.gguf}"
OUT="${2:-$(pwd)/release}"
CHUNK="${CHUNK_BYTES:-$((1900 * 1024 * 1024))}"

[ -f "$GGUF" ] || { echo "НЕТ файла: $GGUF"; exit 1; }
mkdir -p "$OUT"
rm -f "$OUT"/v50-Q4_K_M.gguf.part-* "$OUT/SHA256SUMS" "$OUT/ASSEMBLE.sh"

SIZE=$(stat -c%s "$GGUF")
PARTS=$(( (SIZE + CHUNK - 1) / CHUNK ))
echo "Файл : $GGUF ($SIZE байт)"
echo "Частей: $PARTS по $((CHUNK / 1024 / 1024)) МБ"

split -b "$CHUNK" -d -a 2 "$GGUF" "$OUT/v50-Q4_K_M.gguf.part-"
( cd "$OUT" && sha256sum v50-Q4_K_M.gguf.part-* > SHA256SUMS )

cat > "$OUT/ASSEMBLE.sh" <<'EOS'
#!/bin/bash
# Собрать GGUF из частей и проверить целостность
set -euo pipefail
cat v50-Q4_K_M.gguf.part-* > v50-Q4_K_M.gguf
sha256sum -c SHA256SUMS
echo "Готово: v50-Q4_K_M.gguf"
EOS
chmod +x "$OUT/ASSEMBLE.sh"

ls -lh "$OUT" | tail -n +2
echo ""
echo "Загрузите части в GitHub Release, затем пользователи выполнят ASSEMBLE.sh"
