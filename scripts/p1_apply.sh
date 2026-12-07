#!/usr/bin/env bash
# P1 hardening for the CyberStrike stand. Idempotent, logs to /root/p1-apply.log
set -uo pipefail
TS=$(date +%Y%m%d-%H%M%S)
LOG=/root/p1-apply.log
exec > >(tee -a "$LOG") 2>&1
echo "===== P1 apply start $TS ====="

fail() { echo "FATAL: $*"; exit 1; }

# ---------- 0. backup ----------
mkdir -p /root/backups
tar czf "/root/backups/pre-p1-$TS.tar.gz" \
  /etc/ssh/sshd_config /etc/ssh/sshd_config.d \
  /etc/nginx/nginx.conf /etc/nginx/conf.d /etc/nginx/cyberstrike-tls \
  /etc/fail2ban/jail.local /etc/fail2ban/filter.d 2>/dev/null
chmod 600 "/root/backups/pre-p1-$TS.tar.gz"
echo "[0] backup: /root/backups/pre-p1-$TS.tar.gz ($(stat -c%s "/root/backups/pre-p1-$TS.tar.gz") bytes)"

# ---------- 1. P1-1 SSH ----------
cat > /etc/ssh/sshd_config.d/99-hardening.conf <<'EOF'
# P1-1: key-only access
PermitRootLogin prohibit-password
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
EOF
chmod 600 /etc/ssh/sshd_config.d/99-hardening.conf
sshd -t || fail "sshd config test failed, not reloading"
echo "[1] sshd -t OK; effective:"
sshd -T | grep -Ei '^(permitrootlogin|passwordauthentication|kbdinteractiveauthentication|pubkeyauthentication|maxauthtries) '

# safety net: revert in 15 min unless we confirm a fresh key login
systemctl stop sshd-rollback.timer 2>/dev/null
systemd-run --unit=sshd-rollback --on-active=15min /bin/bash -c \
  'if [ ! -f /root/.ssh-hardening-ok ]; then rm -f /etc/ssh/sshd_config.d/99-hardening.conf; systemctl reload ssh; echo "ROLLBACK sshd $(date)" >> /root/p1-apply.log; fi' >/dev/null 2>&1
systemctl reload ssh
sleep 2
systemctl is-active ssh >/dev/null && echo "[1] ssh reloaded, rollback timer armed (15m)" || fail "ssh not active after reload"

# ---------- 2. P1-5 nginx workers ----------
sed -i -E 's/^worker_processes .*/worker_processes 4;/' /etc/nginx/nginx.conf
grep -n '^worker_processes' /etc/nginx/nginx.conf

# ---------- 3. P1-4 + P1-3 nginx panel ----------
python3 - <<'PY'
import re, sys
p = "/etc/nginx/conf.d/cyberstrike.conf"
s = open(p).read()
orig = s

# rate limit zone at http level (conf.d is included from http context)
if "zone=cs_panel" not in s:
    s = ("# P1-3: brute-force throttle for the panel entry point\n"
         "limit_req_zone $binary_remote_addr zone=cs_panel:10m rate=10r/m;\n"
         "limit_req_status 429;\n\n") + s

# P1-4: assets must stay behind basic auth
s = s.replace("    location /assets/ {\n        auth_basic off;\n",
              "    location /assets/ {\n")
assert "auth_basic off" not in s, "auth_basic off still present"

proxy_headers = """        proxy_pass http://127.0.0.1:4096;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
"""

exact_root = """    # P1-3: only the entry document is throttled, API/SSE traffic is not
    location = / {
        limit_req zone=cs_panel burst=10 nodelay;
        add_header Retry-After 60 always;
""" + proxy_headers + """    }

    location = /index.html {
        limit_req zone=cs_panel burst=10 nodelay;
        add_header Retry-After 60 always;
""" + proxy_headers + """    }

    location / {"""

if "location = / {" not in s:
    s = s.replace("    location / {", exact_root, 1)

if s != orig:
    open(p, "w").write(s)
    print("[3] cyberstrike.conf updated")
else:
    print("[3] cyberstrike.conf already up to date")
PY

nginx -t || fail "nginx -t failed"
systemctl reload nginx || fail "nginx reload failed"
sleep 2
echo "[3] nginx reloaded, workers: $(pgrep -c nginx)"

# ---------- 4. P1-3 fail2ban jail ----------
cat > /etc/fail2ban/filter.d/cyberstrike-401.conf <<'EOF'
# P1-3: basic-auth failures on the CyberStrike panel
[Definition]
failregex = ^<HOST> - \S* \[[^\]]*\] "[A-Z]+ [^"]*" 401
ignoreregex =
EOF
if ! grep -q '^\[cyberstrike-401\]' /etc/fail2ban/jail.local 2>/dev/null; then
  cat >> /etc/fail2ban/jail.local <<'EOF'

[cyberstrike-401]
enabled = true
port = 8773
filter = cyberstrike-401
logpath = /var/log/nginx/access.log
backend = polling
maxretry = 8
findtime = 10m
bantime = 1h
EOF
  echo "[4] jail cyberstrike-401 added"
else
  echo "[4] jail cyberstrike-401 already present"
fi
fail2ban-client -t >/dev/null 2>&1 || fail "fail2ban config test failed"
systemctl restart fail2ban
sleep 3
fail2ban-client status cyberstrike-401 | sed 's/^/[4] /'

# ---------- 5. P1-2 TLS (variant B: separate internal CA for the panel) ----------
TLS=/etc/nginx/cyberstrike-tls
mkdir -p "$TLS"
if [ ! -f "$TLS/ca.crt" ]; then
  openssl req -x509 -newkey rsa:4096 -sha256 -days 3650 -nodes \
    -keyout "$TLS/ca.key" -out "$TLS/ca.crt" \
    -subj "/CN=CyberStrike Internal CA/O=CyberStrike Lab" \
    -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" >/dev/null 2>&1 || fail "CA generation failed"
  echo "[5] internal CA created"
else
  echo "[5] CA already exists, reusing"
fi
openssl req -newkey rsa:2048 -nodes -keyout "$TLS/server.key" -out "$TLS/server.csr" \
  -subj "/CN=194.247.183.45/O=CyberStrike Lab" >/dev/null 2>&1 || fail "CSR generation failed"
printf 'subjectAltName=IP:194.247.183.45,DNS:61113.example.is,DNS:localhost\nbasicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n' > "$TLS/server.ext"
openssl x509 -req -in "$TLS/server.csr" -CA "$TLS/ca.crt" -CAkey "$TLS/ca.key" \
  -CAcreateserial -out "$TLS/server.crt" -days 825 -sha256 -extfile "$TLS/server.ext" >/dev/null 2>&1 \
  || fail "server cert signing failed"
rm -f "$TLS/server.csr" "$TLS/server.ext"
chmod 600 "$TLS/ca.key" "$TLS/server.key"
chmod 644 "$TLS/ca.crt" "$TLS/server.crt"
nginx -t || fail "nginx -t failed after TLS swap"
systemctl reload nginx || fail "nginx reload failed after TLS swap"
echo "[5] panel cert:"
openssl x509 -in "$TLS/server.crt" -noout -subject -issuer -dates -ext subjectAltName | sed 's/^/[5] /'

# ---------- 6. P1-6 config backups ----------
cat > /usr/local/sbin/cs-backup.sh <<'EOF'
#!/usr/bin/env bash
set -uo pipefail
TS=$(date +%Y%m%d-%H%M%S)
DEST=/root/backups
mkdir -p "$DEST"
OUT="$DEST/cs-config-$TS.tar.gz"
FILES=(
  /root/.config/cyberstrike/cyberstrike.jsonc
  /root/.config/cyberstrike/AGENTS.md
  /etc/systemd/system/cyberstrike.service
  /etc/systemd/system/cyberstrike.service.d
  /etc/systemd/system/llama-glm53.service
  /etc/systemd/system/llama-glm53.service.d
  /etc/systemd/system/ollama.service.d
  /etc/systemd/system/llm-shim-ollama.service
  /etc/systemd/system/llm-shim-llama.service
  /opt/llm-shim
  /etc/nginx/nginx.conf
  /etc/nginx/conf.d
  /etc/nginx/.htpasswd_cyberstrike
  /etc/nginx/cyberstrike-tls
  /etc/cyberstrike.env
  /etc/fail2ban/jail.local
  /etc/fail2ban/filter.d
  /etc/ssh/sshd_config.d
  /usr/local/sbin/cs-backup.sh
  /usr/local/sbin/cs-healthcheck.sh
)
EXIST=()
for f in "${FILES[@]}"; do [ -e "$f" ] && EXIST+=("$f"); done
tar czf "$OUT" "${EXIST[@]}" 2>/dev/null
chmod 600 "$OUT"
find "$DEST" -maxdepth 1 -name 'cs-config-*.tar.gz' -mtime +14 -delete
echo "$(date -Is) backup ok: $OUT ($(stat -c%s "$OUT") bytes), kept: $(find "$DEST" -maxdepth 1 -name 'cs-config-*.tar.gz' | wc -l)"
EOF
chmod 750 /usr/local/sbin/cs-backup.sh

cat > /etc/systemd/system/cs-backup.service <<'EOF'
[Unit]
Description=CyberStrike config backup
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/cs-backup.sh
Nice=10
IOSchedulingClass=idle
EOF
cat > /etc/systemd/system/cs-backup.timer <<'EOF'
[Unit]
Description=Daily CyberStrike config backup
[Timer]
OnCalendar=*-*-* 03:30:00
RandomizedDelaySec=300
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now cs-backup.timer >/dev/null 2>&1
/usr/local/sbin/cs-backup.sh | sed 's/^/[6] /'

echo "===== P1 apply done $TS ====="
