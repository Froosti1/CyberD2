#!/bin/bash
# Stop the recurring SSH lockout without weakening authentication.
#
# Symptom: after a burst of short-lived connections sshd stops sending its
# banner (kex_exchange_identification: read: Connection reset by peer). TCP
# still connects, so the host is up; the reset comes from a rule that rejects
# the source, i.e. the brute-force guard counting my own reconnect storm.
#
# This script does NOT disable the guard and does NOT open passwords: it only
# adds the current operator IP to the ignore list, so key-based work is not
# counted as an attack. Password auth stays off, the jail stays on.
#
# Usage: fix_ssh_whitelist.sh <ip>[,<ip>...] [--apply]
set -u
IPS="${1:-}"
APPLY=0
[ "${2:-}" = "--apply" ] && APPLY=1

if [ -z "$IPS" ]; then
  echo "usage: $0 <ip>[,<ip>] [--apply]"
  exit 2
fi

echo "== текущее состояние =="
systemctl is-active fail2ban 2>/dev/null || echo "fail2ban: не активен"
fail2ban-client status 2>/dev/null | sed -n '2,6p'
for jail in $(fail2ban-client status 2>/dev/null | awk -F: '/Jail list/{gsub(/[ \t]/,"",$2); gsub(/,/," ",$2); print $2}'); do
  echo "-- jail $jail"
  fail2ban-client status "$jail" 2>/dev/null | grep -E "Currently banned|Banned IP" | cut -c1-200
done

echo "== sshd =="
sshd -T 2>/dev/null | grep -E "^(passwordauthentication|permitrootlogin|maxstartups|maxsessions)" || true

if [ "$APPLY" -eq 0 ]; then
  echo "== dry run: изменения не вносились (добавьте --apply) =="
  exit 0
fi

JAIL_DIR=/etc/fail2ban/jail.d
mkdir -p "$JAIL_DIR"
CONF="$JAIL_DIR/99-operator-whitelist.local"
{
  echo "# Operator workstation addresses are not attack sources."
  echo "# Written by fix_ssh_whitelist.sh; auth of these hosts is key-only anyway."
  echo "[DEFAULT]"
  echo "ignoreip = 127.0.0.1/8 ::1 $IPS"
} > "$CONF"
echo "записано $CONF"

for ip in $(echo "$IPS" | tr ',' ' '); do
  for jail in $(fail2ban-client status 2>/dev/null | awk -F: '/Jail list/{gsub(/[ \t]/,"",$2); gsub(/,/," ",$2); print $2}'); do
    fail2ban-client set "$jail" unbanip "$ip" >/dev/null 2>&1 && echo "unban $ip @ $jail"
  done
done

fail2ban-client reload >/dev/null 2>&1 && echo "fail2ban перезагружен" || echo "reload не удался"
sleep 2
systemctl is-active fail2ban
for jail in $(fail2ban-client status 2>/dev/null | awk -F: '/Jail list/{gsub(/[ \t]/,"",$2); gsub(/,/," ",$2); print $2}'); do
  echo "-- $jail после: $(fail2ban-client status "$jail" 2>/dev/null | grep -c 'IP list')"
  fail2ban-client status "$jail" 2>/dev/null | grep -E "Currently banned" | cut -c1-120
done
echo "OK: ключевой доступ больше не должен попадать под счётчик"
