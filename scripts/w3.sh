#!/bin/bash
B=/home/acunetix/.acunetix/v_200217097/backend
echo "=== backend dir ==="
ls -la "$B" 2>&1 | head -20
echo
echo "=== is it python source or frozen? ==="
for f in "$B"/*.py "$B"/broker/*.py; do [ -f "$f" ] && echo "  py: $f"; done 2>/dev/null | head -10
echo "--- binary size / type ---"
ls -l "$B"/* 2>/dev/null | awk '{print $5, $9}' | sort -rn | head -10

echo
echo "=== strings: how is the worker started? ==="
for f in "$B"/opsrv; do
  [ -f "$f" ] || continue
  echo "--- $f ---"
  strings -a "$f" 2>/dev/null | grep -E 'wvsc|wvs_worker|/worker|scan_worker|workers' | sort -u | head -25
done

echo
echo "=== systemd unit: what runs the backend ==="
systemctl cat acunetix 2>/dev/null | head -30
echo
echo "=== start.sh ==="
cat /home/acunetix/.acunetix/start.sh 2>/dev/null | head -40
