#!/bin/bash
# Install and enable ufw + fail2ban with SSH-safe ordering.
set -u
export DEBIAN_FRONTEND=noninteractive
exec >> /root/firewall.log 2>&1
echo "=== START $(date -Is)"

apt-get install -y --no-install-recommends ufw fail2ban 2>&1 | tail -5

# allow SSH first, never enable before that
ufw --force reset >/dev/null 2>&1
ufw default deny incoming >/dev/null 2>&1
ufw default allow outgoing >/dev/null 2>&1
ufw allow 22/tcp >/dev/null 2>&1
ufw allow 8773/tcp >/dev/null 2>&1
ufw --force enable >/dev/null 2>&1
echo "--- ufw"
ufw status verbose | head -10

echo "--- fail2ban"
systemctl enable --now fail2ban >/dev/null 2>&1
systemctl is-active fail2ban
sleep 2
fail2ban-client status 2>&1 | head -6

echo "--- ssh still reachable check (local)"
ss -ltn | grep -c ':22 ' || true

echo "=== DONE $(date -Is)"
touch /root/firewall.done
