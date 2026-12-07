#!/bin/bash
# Add the cloud-side scripts and mission prompts to the backup repo, sanitized.
set -u
OUT=/root/cs-backup-20261117
cd "$OUT" || { echo "no repo"; exit 1; }

sanitize() {
  sed -i -E \
    -e 's/Kx9#pQ2!vLm7\$Rt4/<PANEL_PASS>/g' \
    -e 's/cyberstrike:Kx9#pQ2!vLm7\$Rt4/<PANEL_USER>:<PANEL_PASS>/g' \
    -e 's/(AX_(PASS|KEY|TOKEN)=)[^[:space:]]*/\1<REDACTED>/g' \
    "$1"
}

put() {  # src dst
  if [ -f "$1" ]; then cp -f "$1" "$2" && sanitize "$2" && echo "added $2"; else echo "MISSING $1"; fi
}

put /root/patch_inplace.py  panel/patch_inplace.py
put /root/patch_inplace2.py panel/patch_inplace2.py

put /root/mission_wondertech_20261117.txt    missions/mission_wondertech_20261117.txt
put /root/mission_wondertech_v2_20261117.txt missions/mission_wondertech_v2_20261117.txt
put /root/steer_wondertech_20261117.txt      missions/steer_wondertech_20261117.txt

for f in psh2.py push_run.py hcmd_20261117.py mon_20261117.py steer_send_20261117.py \
         mission_launch_20261117.py cleanup_sessions_20261117.py cleanup_shell_sessions_20261117.py \
         spawn_check_20261117.py verify_price_xss_20261117.py; do
  put "/root/$f" "scripts/$f"
done

rm -f SKIPPED.txt
find . -type f ! -name MANIFEST.sha256 ! -path "./.git/*" -print0 | sort -z | xargs -0 sha256sum > MANIFEST.sha256

git add -A
git commit -q -m "Add panel patch scripts, mission prompts and API helper scripts" || echo "nothing to commit"
echo "---STATUS---"
git status --porcelain | head -5
git log --oneline -3
echo "---FILES---"
git ls-files | wc -l
du -sh "$OUT"
