#!/bin/bash
# Assemble a sanitized snapshot of the CyberStrike build, patches, missions and findings.
set -u
OUT=/root/cs-backup-20261117
MARK="$OUT/.cs-backup-marker"

if [ -d "$OUT" ] && [ ! -f "$MARK" ]; then
  echo "REFUSING: $OUT exists and is not ours"
  exit 1
fi
rm -rf "$OUT"
mkdir -p "$OUT"/{mcp,panel,configs,missions,reports,scripts,evidence}
echo "backup-2026-11-17" > "$MARK"

sanitize() {
  # first arg: file, rest ignored
  sed -i -E \
    -e 's/Kx9#pQ2!vLm7\$Rt4/<PANEL_PASS>/g' \
    -e 's/cyberstrike:Kx9#pQ2!vLm7\$Rt4/<PANEL_USER>:<PANEL_PASS>/g' \
    -e 's/(AX_(PASS|KEY|TOKEN)=)[^[:space:]]*/\1<REDACTED>/g' \
    -e 's/(password[\"'\'']?[[:space:]]*[:=][[:space:]]*[\"'\'']?)[^\"'\'',[:space:]]{6,}/\1<REDACTED>/Ig' \
    "$1"
}

copy_sanitized() {  # src dst
  if [ -f "$1" ]; then cp -f "$1" "$2" && sanitize "$2"; else echo "MISSING $1" >> "$OUT/SKIPPED.txt"; fi
}

# --- MCP server + diff -------------------------------------------------------
copy_sanitized /opt/axmcp/server.py "$OUT/mcp/server.py"
FIRST=$(ls -tr /opt/axmcp/server.py.*.bak 2>/dev/null | head -1)
if [ -n "${FIRST:-}" ]; then
  cp -f "$FIRST" "$OUT/mcp/server.py.orig"
  diff -u "$OUT/mcp/server.py.orig" "$OUT/mcp/server.py" > "$OUT/mcp/server.py.diff" || true
fi

# --- panel patches ----------------------------------------------------------
for f in /root/patch_inplace.py /root/patch_inplace2.py /root/patch_web.py; do
  copy_sanitized "$f" "$OUT/panel/$(basename "$f")"
done
ORIG=/root/backup/index-x50gLlH2.js.20261117-115605.orig
if [ -f "$ORIG" ]; then
  cp -f "$ORIG" /tmp/panel-orig.js
  cp -f /opt/cyberstrike/web/assets/index-x50gLlH2.js /tmp/panel-now.js
  diff -u /tmp/panel-orig.js /tmp/panel-now.js > "$OUT/panel/index-x50gLlH2.diff" 2>/dev/null || true
  wc -c "$OUT/panel/index-x50gLlH2.diff" > "$OUT/panel/index-x50gLlH2.diff.size"
  rm -f /tmp/panel-orig.js /tmp/panel-now.js
else
  echo "MISSING $ORIG" >> "$OUT/SKIPPED.txt"
fi
cat > "$OUT/panel/NOTES.md" <<'EOF'
# Panel bundle patch

The panel serves `/opt/cyberstrike/web` (CYBERSTRIKE_WEB_DIR), not the package copy.

Applied to `assets/index-x50gLlH2.js` in place:

1. `C=()=>I().review.mode()??"git"` -> `C=()=>I()?.review?.mode?.()??"git"`
2. `A=()=>I().review.file()` -> `A=()=>I()?.review?.file?.()`
3. inside `function Ktt(){...}`: `i().project` -> `i()?.project`, `i().status` -> `i()?.status`,
   `i().set("project"` -> `i()?.set?.("project"`

Rationale: on the draft-session page the session-view accessor returns `undefined`,
so `I().review` threw `TypeError: Cannot read properties of undefined (reading 'review')`.

Do not swap `index.html` to a new asset name: lazy chunks then load a second copy of the
bundle and the Settings context provider is lost. Patch in place.

Rollback: `/root/backup/index-x50gLlH2.js.<stamp>.orig` and `patch_inplace*.py` keep backups.
EOF

# --- configs (no secrets) ---------------------------------------------------
[ -f /etc/nginx/conf.d/cyberstrike.conf ] && cp -f /etc/nginx/conf.d/cyberstrike.conf "$OUT/configs/nginx-cyberstrike.conf"
[ -f /etc/systemd/system/cyberstrike.service ] && cp -f /etc/systemd/system/cyberstrike.service "$OUT/configs/cyberstrike.service"
if [ -f /etc/cyberstrike.env ]; then
  sed -E 's/=.*/=<REDACTED>/' /etc/cyberstrike.env > "$OUT/configs/cyberstrike.env.keys-only"
fi
cat > "$OUT/configs/SECRETS.md" <<'EOF'
Excluded on purpose: `/etc/cyberstrike.env` values, `/etc/nginx/.htpasswd_cyberstrike`,
`/root/.ax.env`, `/root/.ax.token`, every SSH private key, Acunetix session tokens and the
panel password. `cyberstrike.env.keys-only` lists variable names only.
EOF

# --- missions ---------------------------------------------------------------
for f in /root/mission_ax_prompt.txt /root/exploit_mission_prompt.txt /root/wt_mission_prompt.txt /root/mission_sqli.txt; do
  [ -f "$f" ] && cp -f "$f" "$OUT/missions/$(basename "$f")"
done

# --- reports ----------------------------------------------------------------
copy_sanitized /root/engagements/wondertech.ua/REPORT.md "$OUT/reports/wondertech-REPORT.md"
copy_sanitized /root/engagements/wondertech.ua/REPORT-mission-20261117.md "$OUT/reports/wondertech-REPORT-mission-20261117.md"
copy_sanitized /root/engagements/testaspnet.vulnweb.com/REPORT.md "$OUT/reports/testaspnet-REPORT.md"
copy_sanitized /root/engagements/testaspnet.vulnweb.com/EXPLOIT-INDEX.md "$OUT/reports/testaspnet-EXPLOIT-INDEX.md"
for f in /root/engagements/wondertech.ua/acunetix/*.md; do
  [ -f "$f" ] && copy_sanitized "$f" "$OUT/reports/$(basename "$f")"
done

# --- scripts ----------------------------------------------------------------
for f in /root/ax_*.py /root/verify_price_xss*.py /root/mission_launch_20261117.py \
         /root/mon_20261117.py /root/steer_send_20261117.py /root/psh2.py /root/push_run.py \
         /root/hcmd_20261117.py /root/cleanup_sessions_20261117.py /root/cleanup_shell_sessions_20261117.py \
         /root/cleanup_two_sessions_20261117.py /root/spawn_check_20261117.py \
         /root/ui_check_panel2_20261117.py /root/ui_diag_panel_20261117.py \
         /root/bash_tool_check2_20261117.py /root/refresh_findings_20261117.py; do
  [ -f "$f" ] && copy_sanitized "$f" "$OUT/scripts/$(basename "$f")"
done

# --- evidence ---------------------------------------------------------------
for f in /root/engagements/wondertech.ua/evidence/panel-new-session-20261117.png \
         /root/engagements/wondertech.ua/evidence/cables-xss-executed.png \
         /root/engagements/wondertech.ua/evidence/mission-baseline.html \
         /root/engagements/wondertech.ua/evidence/mission-exploit.html \
         /root/engagements/wondertech.ua/evidence/cables-price-filter-xss.txt; do
  [ -f "$f" ] && cp -f "$f" "$OUT/evidence/$(basename "$f")"
done
{
  echo "# Evidence index (sha256)"
  cd "$OUT/evidence" || exit 0
  for f in *; do [ -f "$f" ] && sha256sum "$f"; done
} > "$OUT/evidence/EVIDENCE.sha256"

# --- readme -----------------------------------------------------------------
cat > "$OUT/README.md" <<'EOF'
# CyberStrike build backup - 2026-11-17

Snapshot of the CyberStrike deployment on the VPS and of the work done on it:

- `mcp/` - patched Acunetix MCP bridge (`/opt/axmcp/server.py`): shared API token,
  automatic re-login on 401, full cursor pagination, filtering by the scan's target,
  PDF report generation. `server.py.diff` shows the change against the pre-patch file.
- `panel/` - the frontend fix for the new-session crash (`reading 'review'`,
  "Settings context must be used within a context provider"), the scripts that apply it
  and a diff of the patched bundle.
- `configs/` - nginx vhost, systemd unit and the list of environment variable names
  (values are not included).
- `missions/` - prompts used for the wondertech.ua missions.
- `reports/` - engagement reports and the Acunetix finding exports for scans
  `7209c16a-...` (XSS profile) and `c3404c20-...` (full scan).
- `scripts/` - MCP/API helpers used for the work (panel password replaced with `<PANEL_PASS>`).
- `evidence/` - panel screenshot, XSS execution screenshot, baseline/exploit HTML pair
  for the price-filter XSS and their checksums.

## Verified behaviour

- panel: `systemctl is-active cyberstrike` = active, `/global/health` healthy,
  new session page opens without JS exceptions in Chrome 131;
- bash tool: runs commands in the session working directory;
- Acunetix: scan started from the tool, findings imported (420 rows on the running scan),
  PDF report generated.

See `RESTORE.md` for how to re-apply the patches on a fresh install.
EOF

cat > "$OUT/RESTORE.md" <<'EOF'
# Restore

1. Copy `mcp/server.py` to `/opt/axmcp/server.py` and restart the MCP client (the panel).
   It reads `/root/.ax.env` with `AX_URL`, `AX_USER`, `AX_PASS` (this Acunetix build expects
   `logout_previous: true`; the token is cached in `/root/.ax.token`).
2. Apply the panel fix: run `panel/patch_inplace.py`, then `panel/patch_inplace2.py`
   (both patch `/opt/cyberstrike/web/assets/index-x50gLlH2.js` in place and keep backups in
   `/root/backup/`). Do not rename the asset: lazy chunks would load a second bundle copy.
3. nginx: `configs/nginx-cyberstrike.conf` expects `/etc/nginx/.htpasswd_cyberstrike`;
   create it with `htpasswd -c`.
4. systemd: `configs/cyberstrike.service` expects `/etc/cyberstrike.env` with
   `CYBERSTRIKE_WEB_DIR=/opt/cyberstrike/web` and the API credentials.

Skipped on purpose: all secrets (see `configs/SECRETS.md`).
EOF

# --- manifest + git ---------------------------------------------------------
cd "$OUT" || exit 1
find . -type f ! -name MANIFEST.sha256 ! -path "./.git/*" -print0 | sort -z | xargs -0 sha256sum > MANIFEST.sha256
git init -q
git config user.email "backup@localhost"
git config user.name "CyberStrike backup"
git config core.sshCommand "ssh -i /root/.ssh/deploy_repo_aiedit -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
git remote add origin git@github.com:B1tBit/CyberStrike-fork.git 2>/dev/null || git remote set-url origin git@github.com:B1tBit/CyberStrike-fork.git
git add -A
git commit -q -m "Backup 2026-11-17: Acunetix MCP fixes, panel new-session fix, wondertech.ua missions and findings"
echo "---TREE---"
find . -type f -not -path "./.git/*" | sort
echo "---COMMIT---"
git log --oneline -1
du -sh "$OUT"
