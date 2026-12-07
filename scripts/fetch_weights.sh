#!/bin/bash
# Сборка весов v50 из базы GLM-4.7-Flash и LoRA-адаптера из этого репозитория.
#
#   fetch_weights.sh            проверить окружение и показать план
#   fetch_weights.sh --build    выполнить merge → GGUF → Q4_K_M → ollama create
#
# Ожидает:
#   BASE_DIR   каталог базовой модели (по умолчанию /root/hf/GLM-4.7-Flash)
#   LLAMA_CPP  каталог llama.cpp (по умолчанию /root/llama.cpp)
#   REPO       корень репозитория (вычисляется от пути скрипта)
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BASE_DIR="${BASE_DIR:-/root/hf/GLM-4.7-Flash}"
LLAMA_CPP="${LLAMA_CPP:-/root/llama.cpp}"
ADAPTER="${ADAPTER:-$REPO/models/v50-lora}"
WORK="${WORK:-/root/merge/v50}"
MODELFILE="$REPO/models/Modelfile-v50"
TAG="glm-4.7-flash-ft:v50"

say() { printf '%s\n' "$*"; }

say "Репозиторий : $REPO"
say "База        : $BASE_DIR"
say "Адаптер     : $ADAPTER"
say "llama.cpp   : $LLAMA_CPP"
say "Выход       : $WORK"
say ""

[ -f "$ADAPTER/adapter_model.safetensors" ] || {
  say "НЕТ адаптера. Выполните: git lfs install && git lfs pull"
  exit 1
}
[ -d "$BASE_DIR" ] || { say "НЕТ базовой модели: $BASE_DIR"; exit 1; }
[ -x "$LLAMA_CPP/convert_hf_to_gguf.py" ] || [ -f "$LLAMA_CPP/convert_hf_to_gguf.py" ] || {
  say "НЕТ llama.cpp в $LLAMA_CPP"; exit 1
}

if [ "${1:-}" != "--build" ]; then
  say "План: merge_lora → convert_hf_to_gguf (f16) → llama-quantize Q4_K_M → ollama create $TAG"
  say "Запуск: $0 --build"
  exit 0
fi

mkdir -p "$WORK"
rm -f "$WORK/v50-f16.gguf" "$WORK/v50-Q4_K_M.gguf"

say "[1/4] слияние адаптера с базой"
BASE_DIR="$BASE_DIR" ADAPTER_DIR="$ADAPTER" OUT_DIR="$WORK" \
  python3 "$REPO/scripts/merge_lora.py"

say "[2/4] конвертация в GGUF f16"
python3 "$LLAMA_CPP/convert_hf_to_gguf.py" "$WORK" \
  --outfile "$WORK/v50-f16.gguf" --outtype f16

say "[3/4] квантование Q4_K_M"
QUANT="$(command -v llama-quantize || echo /usr/local/lib/ollama/llama-quantize)"
LD_LIBRARY_PATH=/usr/local/lib/ollama "$QUANT" \
  "$WORK/v50-f16.gguf" "$WORK/v50-Q4_K_M.gguf" Q4_K_M 32

say "[4/4] регистрация тега $TAG"
# Modelfile ссылается на абсолютный путь — подставляем фактический
sed "s#^FROM .*#FROM $WORK/v50-Q4_K_M.gguf#" "$MODELFILE" > "$WORK/Modelfile"
ollama create "$TAG" -f "$WORK/Modelfile"
ollama list | grep -F "$TAG" || true

say ""
say "Готово. Веса: $WORK/v50-Q4_K_M.gguf"
