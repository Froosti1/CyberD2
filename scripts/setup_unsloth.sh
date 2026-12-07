#!/bin/bash
# Install Unsloth in an isolated venv, without touching the working system.
#
# Why isolated: the system python currently trains successfully with
# torch 2.15.0+cu132 / transformers 5.23.0 / peft 0.22.0 / trl 1.18.2. A global
# unsloth install could pull different pins and break the pipeline that works.
# --system-site-packages lets the venv reuse those exact versions and only add
# unsloth on top; nothing in /usr/lib/python3 is modified.
#
# Why at all: Unsloth puts LoRA on the MoE expert layers (gate_up_proj,
# down_proj) and reports 2.6x throughput with >15% less VRAM for GLM-4.7-Flash.
# Our train_v5.py adapts attention + one shared expert out of 65, which is the
# likely reason five rounds moved style but not capability.
set -u
LOG=/root/setup_unsloth.log
exec >"$LOG" 2>&1
set -x

VENV=/root/venv-unsloth
cd /root || exit 1
rm -f /root/setup_unsloth.done /root/setup_unsloth.fail

python3 -m venv --system-site-packages "$VENV" || { touch /root/setup_unsloth.fail; exit 1; }
"$VENV/bin/python" -c "import torch, transformers; print('reused:', torch.__version__, transformers.__version__)" \
  || { touch /root/setup_unsloth.fail; exit 1; }

"$VENV/bin/pip" install --upgrade pip >/dev/null 2>&1

# unsloth first; unsloth_zoo comes as its dependency
"$VENV/bin/pip" install --upgrade unsloth unsloth_zoo 2>&1 | tail -30 \
  || { touch /root/setup_unsloth.fail; exit 1; }

# --- smoke test: import, version, and the entry points we intend to use
"$VENV/bin/python" - <<'PY' || { touch /root/setup_unsloth.fail; exit 1; }
import torch, transformers
print("torch", torch.__version__, "| cuda", torch.version.cuda, "| gpus", torch.cuda.device_count())
print("transformers", transformers.__version__)
import unsloth
print("unsloth", getattr(unsloth, "__version__", "?"))
from unsloth import FastLanguageModel
print("FastLanguageModel OK")
try:
    from unsloth import FastModel
    print("FastModel OK")
except Exception as exc:
    print("FastModel недоступен:", type(exc).__name__)
PY

touch /root/setup_unsloth.done
echo UNSLOTH_SETUP_OK
