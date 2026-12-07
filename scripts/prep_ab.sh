#!/bin/bash
# Prepare the panel for the sampling/gating A/B:
#  1. put the :zi and :sg tags into the whitelist (temporarily),
#  2. fix the stale global default model (glm-4.7-flash-ft:v16 -> combat tag),
#  3. regenerate the provider model map and restart the service,
#  4. verify what the API actually serves.
set -u
CFG=/root/.config/cyberstrike/cyberstrike.jsonc
WL=/root/.config/cyberstrike/models.whitelist
TS=$(date -u +%Y%m%d-%H%M%S)

cp -a "$CFG" "$CFG.bak-ab-$TS" || exit 1
cp -a "$WL"  "$WL.bak-ab-$TS"  || exit 1
echo "backups: $CFG.bak-ab-$TS , $WL.bak-ab-$TS"

grep -q '^glm-4.7-flash-cyber:zi|' "$WL" || \
  echo 'glm-4.7-flash-cyber:zi|GLM-4.7-Flash Cyber (zi: рекоменд. сэмплинг)|73728|8192' >> "$WL"
grep -q '^glm-4.7-flash-cyber:sg|' "$WL" || \
  echo 'glm-4.7-flash-cyber:sg|GLM-4.7-Flash Cyber (sg: sigmoid + рекоменд.)|73728|8192' >> "$WL"

# the old default pointed at a tag that is not in the map at all
python3 - "$CFG" <<'PY'
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
old = '"model": "ollama-local/glm-4.7-flash-ft:v16"'
new = '"model": "ollama-local/glm-4.7-flash-cyber:latest"'
if old in s:
    s = s.replace(old, new, 1)
    open(p, "w", encoding="utf-8").write(s)
    print("default model ->", new)
else:
    print("default model already ok")
PY

python3 /root/sync_models.py --restart 2>&1 | tail -6

echo "--- API model list ---"
curl -s -m 15 -u cyberstrike:${PANEL_PASSWORD:-CHANGE_ME} http://127.0.0.1:4096/config/providers \
  | grep -o 'glm-4\.[0-9a-z.:-]*' | sort -u
echo "--- unit ---"
systemctl is-active cyberstrike
