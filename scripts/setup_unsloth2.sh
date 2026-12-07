#!/bin/bash
# Second attempt at Unsloth, after the first one pulled its own torch and broke.
#
# What went wrong: `pip install unsloth` resolved a *different* torch build into
# the venv, and that build needs libnccl.so.2, which this host does not provide.
# The system torch (2.15.0+cu132) works, so the fix is not to add NCCL but to
# stop pip from replacing torch at all.
#
# Method:
#   1. fresh venv with --system-site-packages (reuses the working torch);
#   2. install unsloth and unsloth_zoo with --no-deps;
#   3. constraints file pinning every core package to the exact version the
#      working pipeline uses, so later `pip install` calls cannot swap them;
#   4. iterative resolution: import unsloth, and for each missing module install
#      the corresponding small package under those constraints, retry (<= 12).
set -u
LOG=/root/setup_unsloth2.log
exec >"$LOG" 2>&1
set -x

VENV=/root/venv-unsloth
CONS=/root/constraints.txt
cd /root || exit 1
rm -f /root/setup_unsloth2.done /root/setup_unsloth2.fail

rm -rf "$VENV"
python3 -m venv --system-site-packages "$VENV" || { touch /root/setup_unsloth2.fail; exit 1; }
"$VENV/bin/python" -c "import torch, transformers; print('system reused:', torch.__version__, transformers.__version__)" \
  || { touch /root/setup_unsloth2.fail; exit 1; }

cat > "$CONS" <<'EOF'
torch==2.15.0+cu132
transformers==5.23.0
tokenizers==0.22.1
peft==0.22.0
trl==1.18.2
datasets==5.2.0
accelerate==1.16.0
bitsandbytes==0.50.2
numpy==2.3.4
EOF

"$VENV/bin/pip" install --upgrade pip >/dev/null 2>&1
"$VENV/bin/pip" install --no-deps unsloth unsloth_zoo 2>&1 | tail -8 \
  || { touch /root/setup_unsloth2.fail; exit 1; }

# module name -> pip package name, for the iterative resolution step
declare -A MAP=(
  [yaml]=pyyaml [tyro]=tyro [cut_cross_entropy]=cut_cross_entropy
  [sentencepiece]=sentencepiece [protobuf]=protobuf [google]=protobuf
  [hf_transfer]=hf_transfer [triton]=triton [xformers]=xformers
  [torchao]=torchao [einops]=einops [pandas]=pandas [psutil]=psutil
  [PIL]=pillow [requests]=requests [tqdm]=tqdm [packaging]=packaging
  [safetensors]=safetensors [huggingface_hub]=huggingface_hub
)

ok=0
for attempt in $(seq 1 12); do
  out=$("$VENV/bin/python" -c "import unsloth; from unsloth import FastLanguageModel; print('OK', getattr(unsloth,'__version__','?'))" 2>&1)
  echo "attempt $attempt: $out" | tail -3
  if echo "$out" | grep -q "^OK"; then ok=1; break; fi
  mod=$(echo "$out" | sed -n "s/.*No module named '\([^'.]*\).*/\1/p" | head -1)
  if [ -z "$mod" ]; then
    echo "не удалось определить модуль из ошибки"; break
  fi
  pkg="${MAP[$mod]:-$mod}"
  echo "installing missing: $pkg (for module $mod)"
  "$VENV/bin/pip" install -c "$CONS" "$pkg" 2>&1 | tail -4
done

if [ "$ok" -ne 1 ]; then
  touch /root/setup_unsloth2.fail
  echo "UNSLOTH_UNRESOLVED"
  exit 1
fi

"$VENV/bin/python" - <<'PY' || { touch /root/setup_unsloth2.fail; exit 1; }
import torch, transformers, unsloth
print("torch", torch.__version__, "cuda", torch.version.cuda, "gpus", torch.cuda.device_count())
print("transformers", transformers.__version__)
print("unsloth", getattr(unsloth, "__version__", "?"))
from unsloth import FastLanguageModel
print("FastLanguageModel OK")
from trl import SFTTrainer, SFTConfig
print("SFTTrainer/SFTConfig OK")
PY

touch /root/setup_unsloth2.done
echo UNSLOTH2_OK
