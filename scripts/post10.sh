set +e
echo "=== SYSTEMCTL --FAILED ==="
systemctl --failed --no-pager
echo
echo "FAILED_COUNT=$(systemctl --failed --no-legend --no-pager | wc -l)"
echo
echo "=== BOOT ==="
echo "boot_id=$(cat /proc/sys/kernel/random/boot_id)"
echo "uptime=$(uptime -p)"
echo "started=$(uptime -s)"
echo "last_boot=$(who -b 2>/dev/null | sed 's/^ *//')"
echo
echo "=== CORE UNITS ==="
for u in cyberstrike ollama-shim ollama docker nginx NetworkManager network-online.target ssh fail2ban redis-server; do
  printf '%-26s active=%-10s enabled=%s\n' "$u" "$(systemctl is-active "$u" 2>/dev/null)" "$(systemctl is-enabled "$u" 2>/dev/null)"
done
echo
echo "=== MASK CHECK ==="
echo "nm_wait=$(systemctl is-enabled NetworkManager-wait-online.service 2>&1 | head -1)"
echo "nm_link=$(readlink -f /etc/systemd/system/NetworkManager-wait-online.service 2>&1)"
echo
echo "=== APP HEALTH ==="
echo "api=$(curl -s -o /dev/null -w '%{http_code}' -m 10 http://127.0.0.1:4096/session)"
echo "runners=$(pgrep -fc cs-run.sh)"
echo "load=$(cut -d' ' -f1-3 /proc/loadavg)"
echo "clear_patch=$(grep -aocF 'evidence_request_ids=[];' /usr/lib/node_modules/@cyberstrike-io/cyberstrike-linux-x64/bin/cyberstrike)"
echo "trigger=$(sqlite3 /root/.local/share/cyberstrike/cyberstrike.db "select count(*) from sqlite_master where type='trigger';")"
echo "vulns=$(sqlite3 /root/.local/share/cyberstrike/cyberstrike.db 'select count(*) from vulnerability;')"
echo "empty_aff=$(sqlite3 /root/.local/share/cyberstrike/cyberstrike.db "select count(*) from vulnerability where affected_endpoints is null or affected_endpoints='[]';")"
echo
echo "=== NETWORK ==="
ip -4 -o addr show scope global | awk '{print $2, $4}'
ip route | head -2
