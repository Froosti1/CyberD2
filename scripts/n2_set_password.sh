#!/bin/bash
# Set the panel server password, align nginx basic auth with it, restart and verify.
set -u
PW=$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-16)

cat > /etc/cyberstrike.env <<EOF
HOME=/root
CYBERSTRIKE_WEB_DIR=/opt/cyberstrike/web
CYBERSTRIKE_SERVER_PASSWORD=$PW
EOF
chmod 600 /etc/cyberstrike.env

htpasswd -bc /etc/nginx/.htpasswd_cyberstrike cyberstrike "$PW" 2>/dev/null
printf 'user=cyberstrike\npassword=%s\n' "$PW" > /root/panel-password.txt
chmod 600 /root/panel-password.txt

systemctl restart cyberstrike
sleep 10
echo "--- service"
systemctl is-active cyberstrike
systemctl show -p NRestarts --value cyberstrike
echo "--- health direct"
curl -s -m 10 -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:4096/global/health
curl -s -m 10 http://127.0.0.1:4096/global/health | head -c 200; echo
echo "--- nginx"
systemctl is-active nginx
curl -sk -m 15 -u "cyberstrike:$PW" -o /dev/null -w "panel_auth=%{http_code}\n" https://127.0.0.1:8773/
curl -sk -m 15 -o /dev/null -w "panel_noauth=%{http_code}\n" https://127.0.0.1:8773/
echo "--- index asset"
curl -sk -m 15 -u "cyberstrike:$PW" https://127.0.0.1:8773/ | grep -o 'assets/index-[A-Za-z0-9_-]*\.js' | head -2
echo "--- ports"
ss -ltn | grep -E ':(4096|8773)\b'
echo "--- journal tail"
journalctl -u cyberstrike -n 5 --no-pager | tail -5
