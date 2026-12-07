#!/bin/bash
# Rebuild the champion GGUF with the documented gating fix.
#
# Root cause (verified in llama.cpp source and in the model's own config):
#   * zai-org/GLM-4.7-Flash config.json does NOT contain "scoring_func";
#   * llama.cpp's converter only writes the gating function WHEN that key exists
#     (conversion/base.py: find_hparam(["scoring_func", ...]) -> add_expert_gating_func);
#   * without the key the runtime falls back to softmax, while the architecture
#     was trained with sigmoid;
#   * upstream reports this exact mismatch as the cause of endless looping, and
#     Unsloth fixed it by adding "scoring_func": "sigmoid" to config.json.
# Our /root/hf/GLM-4.7-Flash/config.json and /root/merge/v26/config.json both
# lack the key, and the GGUF carries only general.architecture - so our builds
# are the affected variant.
#
# This script adds the key to the merged checkpoint's config, re-converts,
# re-quantizes to Q4_K_M, and creates a separate tag. The current champion tag
# is left untouched, so nothing is lost if the change does not help.
set -u
LOG=/root/rebuild_sigmoid.log
exec >"$LOG" 2>&1
set -x

SRC=/root/merge/v26
OUT_TAG=glm-4.7-flash-cyber:sg
NAME=v26s
G16=/root/merge/$NAME-f16.gguf
G4=/root/merge/$NAME-Q4_K_M.gguf

cd /root || exit 1
rm -f /root/rebuild_sigmoid.done /root/rebuild_sigmoid.fail

# --- 1. patch config with a verified, minimal edit
python3 - <<'PY' || { touch /root/rebuild_sigmoid.fail; exit 1; }
import json, shutil, datetime, sys
p = "/root/merge/v26/config.json"
cfg = json.load(open(p, encoding="utf-8"))
if cfg.get("scoring_func") == "sigmoid":
    print("scoring_func уже sigmoid")
    sys.exit(0)
stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
shutil.copy2(p, p + ".bak-sigmoid-" + stamp)
before = len(cfg)
cfg["scoring_func"] = "sigmoid"
json.dump(cfg, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
check = json.load(open(p, encoding="utf-8"))
assert check["scoring_func"] == "sigmoid", "ключ не записался"
assert len(check) == before + 1, "изменилось число ключей: %d -> %d" % (before, len(check))
for k in ("model_type", "num_hidden_layers", "n_routed_experts", "vocab_size"):
    assert check.get(k) == cfg.get(k), "изменён ключ %s" % k
print("config пропатчен, бэкап .bak-sigmoid-%s, ключей %d" % (stamp, len(check)))
PY

# --- 2. convert and quantize
cd /root/llama.cpp || { touch /root/rebuild_sigmoid.fail; exit 1; }
rm -f "$G16" "$G4"
python3 convert_hf_to_gguf.py "$SRC" --outfile "$G16" --outtype f16 \
  || { touch /root/rebuild_sigmoid.fail; exit 1; }

# --- 3. prove the metadata now carries the gating function
python3 - <<'PY' || { touch /root/rebuild_sigmoid.fail; exit 1; }
import sys
from gguf import GGUFReader
r = GGUFReader("/root/merge/v26s-f16.gguf")
found = {}
for key, field in r.fields.items():
    if "gating" in key or "scoring" in key or key == "general.architecture":
        try:
            val = field.contents()
        except Exception:
            val = "?"
        found[key] = val
print("метаданные:", found)
if not any("gating" in k for k in found):
    print("ОШИБКА: expert_gating_func не записан")
    sys.exit(1)
PY

LD_LIBRARY_PATH=/usr/local/lib/ollama /usr/local/lib/ollama/llama-quantize \
  "$G16" "$G4" Q4_K_M 32 || { touch /root/rebuild_sigmoid.fail; exit 1; }
rm -f "$G16"

# --- 4. tag with the vendor's tool-calling parameters
cat > /root/Modelfile-sg <<EOF
FROM $G4
RENDERER glm-4.7
PARSER glm-4.7
PARAMETER num_ctx 73728
PARAMETER temperature 0.7
PARAMETER top_p 1.0
PARAMETER min_p 0.01
PARAMETER repeat_penalty 1.0
EOF
ollama create "$OUT_TAG" -f /root/Modelfile-sg || { touch /root/rebuild_sigmoid.fail; exit 1; }

touch /root/rebuild_sigmoid.done
echo SIGMOID_REBUILD_OK
