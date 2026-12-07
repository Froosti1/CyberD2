#!/bin/bash
# Point the panel's llama-local provider at the shim (8091) so the tool
# format gets converted the same way the working bench path does.
set -e
CFG=/root/.config/cyberstrike/cyberstrike.jsonc
cp -a "$CFG" "$CFG.bak-20261201-llama-shim"

python3 - "$CFG" <<'PYEOF'
import sys
path = sys.argv[1]
src = open(path, encoding="utf-8").read()
old = "http://127.0.0.1:8090/v1"
new = "http://127.0.0.1:8091/v1"
assert old in src, "8090 baseURL not found"
src = src.replace(old, new, 1)
open(path, "w", encoding="utf-8").write(src)
print("llama-local baseURL -> shim 8091")
PYEOF

systemctl restart cyberstrike
sleep 6
systemctl is-active cyberstrike
curl -s -m 10 http://127.0.0.1:4096/global/health | head -c 80
