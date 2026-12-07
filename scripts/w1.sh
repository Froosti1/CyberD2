#!/bin/bash
S=/home/acunetix/.acunetix/v_200217097/scanner
B=/home/acunetix/.acunetix/v_200217097/backend
P=$(awk -F= '/connection.pass/ {print $2}' /home/acunetix/.acunetix/wvs.ini | tr -d '\r')
PSQL=/home/acunetix/.acunetix/v_200217097/database/bin/psql
Q() { PGPASSWORD=$P $PSQL -h 127.0.0.1 -p 35432 -U acunetix -d wvs -tAc "$1" 2>&1; }

echo "=== 1. DB STATE ==="
Q "select count(*) from scan_sessions" | sed 's/^/scan_sessions=/'
Q "select count(*) from workers" | sed 's/^/workers=/'
Q "select scan_id, next_run, schedule_disabled from scans" | head -3

echo
echo "=== 2. wvsc /help (full) ==="
cd "$S" && timeout 15 ./wvsc /help 2>&1 | sed -n '1,90p'
