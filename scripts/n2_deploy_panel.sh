#!/bin/bash
# Deploy the CyberStrike platform on the new server from the verified snapshot.
set -u
export DEBIAN_FRONTEND=noninteractive
exec >> /root/deploy.log 2>&1
echo "=== DEPLOY START $(date -Is)"

SNAP=/root/server-snapshot-20261117
WORK=/root/snap_work
PKGVER=2.0.0-canary.23

echo "--- 0. snapshot"
if [ -f /root/server-snapshot-20261117.tar.gz ]; then
  rm -rf "$WORK"; mkdir -p "$WORK"
  tar -xzf /root/server-snapshot-20261117.tar.gz -C "$WORK"
  SNAP="$WORK/server-snapshot-20261117"
fi
ls "$SNAP" || { echo "NO SNAPSHOT"; exit 1; }

echo "--- 1. htpasswd tool"
command -v htpasswd >/dev/null 2>&1 || apt-get install -y apache2-utils

echo "--- 2. install panel $PKGVER"
npm install -g "@cyberstrike-io/cyberstrike@$PKGVER" 2>&1 | tail -8
echo "npm_rc=$?"
NODE_BIN=$(command -v cyberstrike || echo /usr/lib/node_modules/@cyberstrike-io/cyberstrike/bin/cyberstrike)
echo "bin=$NODE_BIN"
ls -l /usr/lib/node_modules/@cyberstrike-io/ 2>/dev/null

echo "--- 3. web root"
WEB=/opt/cyberstrike/web
mkdir -p "$WEB"
SRCWEB=/usr/lib/node_modules/@cyberstrike-io/cyberstrike/web
if [ -d "$SRCWEB" ]; then
  cp -a "$SRCWEB"/. "$WEB"/
  echo "copied web: $(du -sh $WEB | cut -f1)"
else
  echo "WARN: package has no web/ dir"
fi
grep -o 'assets/index-[A-Za-z0-9_-]*\.js' "$WEB/index.html" 2>/dev/null | head -2

echo "--- 4. env file"
cat > /etc/cyberstrike.env <<'EOF'
HOME=/root
CYBERSTRIKE_WEB_DIR=/opt/cyberstrike/web
EOF
chmod 600 /etc/cyberstrike.env
cat /etc/cyberstrike.env

echo "--- 5. systemd unit"
install -m 644 "$SNAP/etc/systemd/system/cyberstrike.service" /etc/systemd/system/cyberstrike.service
systemctl daemon-reload
systemctl enable cyberstrike
systemctl restart cyberstrike
sleep 8
systemctl is-active cyberstrike
curl -s -m 10 -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:4096/global/health

echo "--- 6. TLS + nginx"
mkdir -p /etc/nginx/cyberstrike-tls
if [ ! -f /etc/nginx/cyberstrike-tls/server.crt ]; then
  openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
    -keyout /etc/nginx/cyberstrike-tls/server.key \
    -out /etc/nginx/cyberstrike-tls/server.crt \
    -subj "/CN=194.247.183.45" 2>&1 | tail -2
  chmod 600 /etc/nginx/cyberstrike-tls/server.key
fi
if [ ! -f /etc/nginx/.htpasswd_cyberstrike ]; then
  PASS=$(openssl rand -base64 12 | tr -d '/+=' | cut -c1-14)
  htpasswd -bc /etc/nginx/.htpasswd_cyberstrike cyberstrike "$PASS"
  echo "$PASS" > /root/panel-password.txt
  chmod 600 /root/panel-password.txt
  echo "panel password written to /root/panel-password.txt"
fi
install -m 644 "$SNAP/etc/nginx/cyberstrike.conf" /etc/nginx/conf.d/cyberstrike.conf
nginx -t 2>&1 | tail -2
systemctl reload nginx
systemctl is-active nginx

echo "--- 7. access checks"
curl -sk -o /dev/null -w "panel_local=%{http_code}\n" https://127.0.0.1:8773/
curl -sk -u "cyberstrike:$(cat /root/panel-password.txt)" -o /dev/null -w "panel_auth=%{http_code}\n" https://127.0.0.1:8773/

echo "--- 8. summary"
ss -ltn | grep -E ':(4096|8773)\b'
echo "=== DEPLOY DONE $(date -Is)"
touch /root/deploy.done
