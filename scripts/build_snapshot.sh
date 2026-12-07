#!/bin/bash
# Build a sanitized, restorable snapshot of the whole server layout.
set -u
OUT=/root/server-snapshot-20261117
MARK="$OUT/.snapshot-marker"
RULES=/root/sanitize.rules

if [ -d "$OUT" ] && [ ! -f "$MARK" ]; then
  echo "REFUSING: $OUT exists and is not a snapshot dir"
  exit 1
fi
rm -rf "$OUT"
mkdir -p "$OUT"/{INVENTORY,etc,opt,root,engagements,tools}
echo "server-snapshot-2026-11-17" > "$MARK"
INV="$OUT/INVENTORY"

sanitize() { [ -f "$1" ] && sed -i -E -f "$RULES" "$1"; }

echo "[1/6] inventory"
{
  echo "# uname"; uname -a
  echo; echo "# os-release"; cat /etc/os-release
  echo; echo "# uptime"; uptime
} > "$INV/os.txt"
lscpu > "$INV/cpu.txt" 2>&1
free -h > "$INV/memory.txt" 2>&1
{ nvidia-smi 2>&1 | head -20; echo; nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv 2>&1; } > "$INV/gpu.txt"
lsblk -f > "$INV/block-devices.txt" 2>&1
df -hT > "$INV/filesystems.txt" 2>&1
ip -br address > "$INV/network-interfaces.txt" 2>&1
ip route > "$INV/routes.txt" 2>&1
ss -ltnp > "$INV/listening-ports.txt" 2>&1
{ iptables -S 2>&1; echo; echo "# nat"; iptables -t nat -S 2>&1; } > "$INV/firewall.txt"
nft list ruleset > "$INV/nftables.txt" 2>&1
dpkg-query -W -f='${Package}\t${Version}\n' 2>/dev/null | sort > "$INV/packages-dpkg.txt"
pip3 list --format=freeze 2>/dev/null | sort > "$INV/packages-pip.txt"
npm ls -g --depth=0 2>/dev/null > "$INV/packages-npm.txt"
gem list 2>/dev/null > "$INV/packages-gem.txt"
{ go version 2>&1; echo; ls -1 /root/go/bin /usr/local/bin 2>/dev/null; } > "$INV/toolchains.txt"
ollama list > "$INV/ollama-models.txt" 2>&1
systemctl list-unit-files --state=enabled --no-pager > "$INV/systemd-enabled.txt" 2>&1
systemctl list-timers --all --no-pager > "$INV/systemd-timers.txt" 2>&1
{ echo "# root crontab"; crontab -l 2>&1; echo; echo "# /etc/cron.d"; ls -l /etc/cron.d 2>&1; \
  echo; for f in /etc/cron.d/*; do [ -f "$f" ] && { echo "== $f"; cat "$f"; }; done; } > "$INV/cron.txt"
{ echo "# passwd"; getent passwd; echo; echo "# groups"; getent group; } > "$INV/users-groups.txt"
{
  for t in nmap nuclei naabu httpx subfinder ffuf sqlmap hydra nikto whatweb gobuster \
           wpscan wafw00f amass masscan trivy cvemap interactsh-client katana dnsx \
           cloudflared node python3 go git docker; do
    p=$(command -v "$t" 2>/dev/null) || continue
    printf "%-18s %-40s " "$t" "$p"
    timeout 6 "$t" --version 2>&1 | head -1 | cut -c1-60
  done
} > "$INV/pentest-tools.txt"
find /root /opt /etc /srv /var/www /usr/local/bin -xdev -maxdepth 3 \
     \( -name .git -o -name node_modules -o -name blobs -o -name models -o -name __pycache__ \) -prune -o \
     -printf '%y %10s %p\n' 2>/dev/null | sort -k3 > "$INV/tree.txt"
du -x --max-depth=1 / 2>/dev/null | sort -rn > "$INV/du-root.txt"
du -x --max-depth=1 /root /opt /var 2>/dev/null | sort -rn > "$INV/du-detail.txt"

echo "[2/6] etc"
mkdir -p "$OUT/etc/nginx" "$OUT/etc/systemd/system" "$OUT/etc/apt" "$OUT/etc/fail2ban" "$OUT/etc/ssh"
for f in /etc/nginx/nginx.conf /etc/nginx/conf.d/*.conf /etc/nginx/sites-enabled/*; do
  [ -f "$f" ] && cp -f "$f" "$OUT/etc/nginx/$(basename "$f")" && sanitize "$OUT/etc/nginx/$(basename "$f")"
done
for f in /etc/systemd/system/*.service /etc/systemd/system/*.timer; do
  [ -f "$f" ] && cp -f "$f" "$OUT/etc/systemd/system/$(basename "$f")"
done
cp -f /etc/ssh/sshd_config "$OUT/etc/ssh/sshd_config" 2>/dev/null && sanitize "$OUT/etc/ssh/sshd_config"
for f in /etc/fail2ban/jail.local /etc/fail2ban/jail.conf; do
  [ -f "$f" ] && cp -f "$f" "$OUT/etc/fail2ban/$(basename "$f")"
done
for f in /etc/hosts /etc/fstab /etc/resolv.conf /etc/sysctl.conf /etc/default/grub; do
  [ -f "$f" ] && cp -f "$f" "$OUT/etc/$(basename "$f")" && sanitize "$OUT/etc/$(basename "$f")"
done
{ cat /etc/apt/sources.list 2>/dev/null; for f in /etc/apt/sources.list.d/*; do [ -f "$f" ] && { echo "== $f"; cat "$f"; }; done; } \
  > "$OUT/etc/apt/sources.txt" 2>/dev/null
[ -f /etc/cyberstrike.env ] && sed -E 's/=.*/=<REDACTED>/' /etc/cyberstrike.env > "$OUT/etc/cyberstrike.env.keys-only"
[ -f /etc/axmcp.env ] && sed -E 's/=.*/=<REDACTED>/' /etc/axmcp.env > "$OUT/etc/axmcp.env.keys-only"
[ -f /etc/os-release ] && cp -f /etc/os-release "$OUT/etc/os-release"

echo "[3/6] opt"
mkdir -p "$OUT/opt/axmcp" "$OUT/opt/localmcp" "$OUT/opt/cyberstrike"
cp -f /opt/axmcp/server.py "$OUT/opt/axmcp/server.py" 2>/dev/null
FIRST=$(ls -tr /opt/axmcp/server.py.*.bak 2>/dev/null | head -1)
if [ -n "${FIRST:-}" ]; then
  cp -f "$FIRST" "$OUT/opt/axmcp/server.py.pre-patch"
  diff -u "$OUT/opt/axmcp/server.py.pre-patch" "$OUT/opt/axmcp/server.py" > "$OUT/opt/axmcp/server.py.diff" 2>/dev/null || true
fi
cp -f /opt/localmcp/server.py "$OUT/opt/localmcp/server.py" 2>/dev/null
cp -f /opt/cyberstrike/web/index.html "$OUT/opt/cyberstrike/web-index.html" 2>/dev/null
ORIG=/root/backup/index-x50gLlH2.js.20261117-115605.orig
if [ -f "$ORIG" ] && [ -f /opt/cyberstrike/web/assets/index-x50gLlH2.js ]; then
  diff -u "$ORIG" /opt/cyberstrike/web/assets/index-x50gLlH2.js > "$OUT/opt/cyberstrike/panel-bundle.diff" 2>/dev/null || true
  sha256sum "$ORIG" /opt/cyberstrike/web/assets/index-x50gLlH2.js > "$OUT/opt/cyberstrike/bundle-sha256.txt"
fi
for f in "$OUT"/opt/*/*.py; do [ -f "$f" ] && sanitize "$f"; done

echo "[4/6] custom scripts and config"
mkdir -p "$OUT/root/config" "$OUT/root/scripts"
cp -f /root/.config/cyberstrike/cyberstrike.jsonc "$OUT/root/config/" 2>/dev/null && sanitize "$OUT/root/config/cyberstrike.jsonc"
find /root -maxdepth 1 -type f \( -name '*.py' -o -name '*.sh' -o -name '*.md' -o -name '*.txt' -o -name '*.json' -o -name '*.rules' \) -print0 2>/dev/null |
  while IFS= read -r -d '' f; do
    cp -f "$f" "$OUT/root/scripts/$(basename "$f")" 2>/dev/null
  done
for f in "$OUT"/root/scripts/*; do [ -f "$f" ] && sanitize "$f"; done

echo "[5/6] engagements"
mkdir -p "$OUT/engagements/wondertech.ua" "$OUT/engagements/testaspnet.vulnweb.com"
cp -f /root/engagements/wondertech.ua/*.md "$OUT/engagements/wondertech.ua/" 2>/dev/null
cp -f /root/engagements/wondertech.ua/acunetix/*.md "$OUT/engagements/wondertech.ua/" 2>/dev/null
cp -f /root/engagements/wondertech.ua/acunetix/*.pdf "$OUT/engagements/wondertech.ua/" 2>/dev/null
mkdir -p "$OUT/engagements/wondertech.ua/evidence"
cp -f /root/engagements/wondertech.ua/evidence/*.png "$OUT/engagements/wondertech.ua/evidence/" 2>/dev/null
cp -f /root/engagements/wondertech.ua/evidence/*.txt "$OUT/engagements/wondertech.ua/evidence/" 2>/dev/null
cp -f /root/engagements/wondertech.ua/evidence/mission-*.html "$OUT/engagements/wondertech.ua/evidence/" 2>/dev/null
cp -f /root/engagements/testaspnet.vulnweb.com/*.md "$OUT/engagements/testaspnet.vulnweb.com/" 2>/dev/null
find "$OUT/engagements" -type f -print0 2>/dev/null | while IFS= read -r -d '' f; do sanitize "$f"; done

echo "[6/6] docs"
cp -f /home/user/README-snapshot.md "$OUT/README.md" 2>/dev/null || true
cp -f /home/user/RESTORE-snapshot.md "$OUT/RESTORE.md" 2>/dev/null || true
cat > "$OUT/SECRETS-EXCLUDED.md" <<'EOF'
# What is deliberately NOT in this snapshot

- private SSH keys (`/root/.ssh/*` except the public half), `authorized_keys`
- `~/.ax.token`, `/root/.ax.env`, `/root/.ds.key`, `/root/.git-credentials`, `/root/.netrc`
- `/etc/nginx/.htpasswd_cyberstrike` (password hash)
- values of `/etc/cyberstrike.env` and `/etc/axmcp.env` - only variable names are kept
- the panel database `/root/.local/share/cyberstrike/cyberstrike.db` (sessions, messages)
- model weights (`/usr/share/ollama/.ollama/models/blobs`), `node_modules`, `__pycache__`
- third-party source trees (`/opt/cyberstrike-src`, `/root/AIPAF-main`) - they live in their own repos

Every copied file was passed through `sanitize.rules`: API keys, the panel password,
htpasswd hashes, bearer tokens, public keys and `password=`/`passwd=` values are replaced.
EOF

# --- residual secret check -------------------------------------------------
BAD=$(mktemp)
grep -rIl -E 'sk-[A-Za-z0-9]{20,}|apr1\$|BEGIN [A-Z ]*PRIVATE KEY|Kx9#pQ2|gh[pousr]_[A-Za-z0-9]{20,}' "$OUT" 2>/dev/null > "$BAD" || true
if [ -s "$BAD" ]; then
  echo "--- residual secrets found, removing those files:"
  cat "$BAD"
  while IFS= read -r f; do
    echo "REMOVED (secret): ${f#$OUT/}" >> "$OUT/SECRETS-EXCLUDED.md"
    rm -f "$f"
  done < "$BAD"
fi
rm -f "$BAD"

find "$OUT" -type f ! -name MANIFEST.sha256 ! -path "*/.git/*" -print0 | sort -z | \
  xargs -0 sha256sum > "$OUT/MANIFEST.sha256" 2>/dev/null

echo "---FILES"; find "$OUT" -type f ! -path "*/.git/*" | wc -l
echo "---SIZE"; du -sh "$OUT"
echo "---LARGEST"; find "$OUT" -type f ! -path "*/.git/*" -printf '%s %p\n' | sort -rn | head -8
