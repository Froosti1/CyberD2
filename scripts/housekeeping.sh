#!/bin/bash
# Remove one-shot shell sessions created by API probing, then report platform state.
set -u
DB=/root/.local/share/cyberstrike/cyberstrike.db

echo "---SESSIONS_BEFORE"
sqlite3 "$DB" "select count(*) from session;"

python3 /root/cleanup_shell_sessions_20261117.py 2>/dev/null | tail -3 || true
python3 /root/cleanup_two_sessions_20261117.py 2>/dev/null | tail -2 || true

echo "---SESSIONS_AFTER"
sqlite3 "$DB" "select count(*) from session;"
sqlite3 "$DB" "select count(*) from session where (select count(*) from part p where p.session_id=session.id)=2;"

echo "---SERVICE"
systemctl is-active cyberstrike
curl -s -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:4096/global/health

echo "---REPORT_TAIL"
tail -5 /root/engagements/wondertech.ua/REPORT-mission-20261117.md

echo "---SCAN"
timeout 120 python3 /root/ax_status_20261117.py 2>&1 | grep 7209c16a || echo "scan query failed"
