#!/bin/bash
# Put the panel back to exactly two models (base + combat) after the experiment.
set -u
WL=/root/.config/cyberstrike/models.whitelist
TS=$(date -u +%Y%m%d-%H%M%S)
cp -a "$WL" "$WL.bak-restore-$TS" || exit 1
grep -vE ':(zi|sg)\|' "$WL" > "$WL.tmp" && mv "$WL.tmp" "$WL"
echo "--- whitelist now ---"
grep -vE '^\s*#' "$WL" | cut -c1-70
python3 /root/sync_models.py --restart 2>&1 | tail -5
echo "--- API ---"
curl -s -m 15 -u cyberstrike:${PANEL_PASSWORD:-CHANGE_ME} http://127.0.0.1:4096/config/providers \
  | grep -o 'glm-4\.[0-9a-z.:-]*' | sort -u
systemctl is-active cyberstrike
