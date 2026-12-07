#!/bin/bash
# Finish the Unsloth install: fix the triton build blocker, then resolve imports.
#
# Blocker: importing unsloth pulls triton, which pip resolved as a source
# distribution and tried to compile (needs Python.h). Two fixes, in order:
#   * install python3-dev so any source build can complete;
#   * prefer binary wheels (--only-binary) so triton does not build at all.
# Core versions stay pinned by /root/constraints.txt, so torch is never replaced.
set -u
LOG=/root/unsloth_finish.log
exec >"$LOG" 2>&1
set -x

VENV=/root/venv-unsloth
CONS=/root/constraints.txt
cd /root || exit 1
rm -f /root/unsloth_finish.done /root/unsloth_finish.fail

export DEBIAN_FRONTEND=noninteractive
if ! dpkg -s python3-dev >/dev/null 2>&1; then
  apt-get install -y python3-dev 2>&1 | tail -5
fi
python3 -c "import sysconfig, os; print('Python.h:', os.path.exists(os.path.join(sysconfig.get_paths()['include'], 'Python.h')))"

# rewrite constraints in case the file was lost
[ -f "$CONS" ] || cat > "$CONS" <<'EOF'
torch==2.15.0+cu132
transformers==5.23.0
peft==0.22.0
trl==1.18.2
datasets==5.2.0
accelerate==1.16.0
bitsandbytes==0.50.2
EOF

# triton: wheel only, so nothing is compiled
"$VENV/bin/pip" uninstall -y triton >/dev/null 2>&1
"$VENV/bin/pip" install -c "$CONS" --only-binary=:all: triton 2>&1 | tail -5

declare -A MAP=(
  [yaml]=pyyaml [tyro]=tyro [cut_cross_entropy]=cut_cross_entropy
  [sentencepiece]=sentencepiece [protobuf]=protobuf [google]=protobuf
  [hf_transfer]=hf_transfer [xformers]=xformers [torchao]=torchao
  [einops]=einops [pandas]=pandas [psutil]=psutil [PIL]=pillow
  [requests]=requests [tqdm]=tqdm [packaging]=packaging
  [safetensors]=safetensors [huggingface_hub]=huggingface_hub
)

ok=0
for attempt in $(seq 1 15); do
  out=$("$VENV/bin/python" -c "import unsloth; from unsloth import FastLanguageModel; print('OK', getattr(unsloth,'__version__','?'))" 2>&1)
  echo "attempt $attempt: $(echo "$out" | tail -2)"
  if echo "$out" | grep -q "^OK"; then ok=1; break; fi
  mod=$(echo "$out" | sed -n "s/.*No module named '\([^'.]*\).*/\1/p" | head -1)
  if [ -z "$mod" ]; then
    echo "ошибка не про отсутствующий модуль — смотрю текст"
    break
  fi
  pkg="${MAP[$mod]:-$mod}"
  echo "installing missing: $pkg (module $mod)"
  "$VENV/bin/pip" install -c "$CONS" --only-binary=:all: "$pkg" 2>&1 | tail -3 \
    || "$VENV/bin/pip" install -c "$CONS" "$pkg" 2>&1 | tail -3
done

[ "$ok" -eq 1 ] || { touch /root/unsloth_finish.fail; echo UNSLOTH_FINISH_FAILED; exit 1; }

"$VENV/bin/python" - <<'PY' || { touch /root/unsloth_finish.fail; exit 1; }
import torch, transformers, unsloth
print("torch", torch.__version__, "cuda", torch.version.cuda, "gpus", torch.cuda.device_count())
print("transformers", transformers.__version__)
print("unsloth", getattr(unsloth, "__version__", "?"))
from unsloth import FastLanguageModel
from trl import SFTTrainer, SFTConfig
print("FastLanguageModel + SFTTrainer OK")
PY

touch /root/unsloth_finish.done
echo UNSLOTH_FINISH_OK
