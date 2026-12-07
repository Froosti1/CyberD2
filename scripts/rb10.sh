set +e
echo "=== BEFORE REBOOT ==="
echo "boot_id=$(cat /proc/sys/kernel/random/boot_id)"
echo "uptime=$(uptime -p)"
echo "service=$(systemctl is-active cyberstrike)"
echo "api=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4096/session)"
echo "failed_before=$(systemctl --failed --no-legend --no-pager | wc -l)"
systemctl --failed --no-legend --no-pager | head -5
echo "nm_wait=$(systemctl is-enabled NetworkManager-wait-online.service 2>&1 | head -1)"
echo "enabled=$(systemctl list-unit-files --state=enabled --no-legend 2>/dev/null | grep -cE 'cyberstrike|ollama-shim')"
echo
echo "--- scheduling reboot in 5s ---"
systemd-run --on-active=5 --unit=cs-reboot10 --collect /sbin/reboot >/dev/null 2>&1
echo "scheduled_rc=$?"
