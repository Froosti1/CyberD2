set +e
echo "=== SQLMAP LOG FILES ==="
ls -l /tmp/sqlmap* /tmp/*.log 2>/dev/null | head -12

echo
echo "=== SQLMAP OUTPUT (injectable?) ==="
for f in /tmp/sqlmap1.log /tmp/sqlmap.log; do
  [ -f "$f" ] || continue
  echo "--- $f ($(stat -c %s $f) bytes)"
  grep -aiE 'injectable|Parameter:|Type:|Title:|Payload:|back-end DBMS|WAF/IPS|not injectable' "$f" 2>/dev/null | head -25
done

echo
echo "=== SQLMAP RESULT DIRS ==="
find /root /tmp -maxdepth 4 -type d -name 'testaspnet*' 2>/dev/null | head -5
find /root/.local/share/sqlmap /root/.sqlmap -name '*.log' -o -name 'log' 2>/dev/null | head -5
ls -la /root/.local/share/sqlmap/output/ 2>/dev/null | head -8

echo
echo "=== SQLMAP INSTALLED? ==="
command -v sqlmap && sqlmap --version 2>&1 | head -2

echo
echo "=== r2 SHELL SCRIPT ==="
if [ -f /tmp/r2.py ]; then
  echo "--- /tmp/r2.py ($(stat -c %s /tmp/r2.py) bytes)"
  head -40 /tmp/r2.py
else
  echo "no /tmp/r2.py"
  ls -l /tmp/*.py 2>/dev/null | head -10
fi

echo
echo "=== MISSION STATUS ==="
D=/root/.local/share/cyberstrike/cyberstrike.db
S=ses_e1cdc499fffe0b6owhskZdfz0p
echo "runners=$(pgrep -fc cs-run.sh) load=$(cut -d' ' -f1 /proc/loadavg)"
timeout 10 sqlite3 -cmd ".timeout 3000" "$D" "select 'tools='||count(*) from part where session_id='$S' and json_extract(data,'\$.type')='tool';"
timeout 10 sqlite3 -cmd ".timeout 3000" "$D" "select 'vulns='||count(*) from part where session_id='$S' and json_extract(data,'\$.type')='tool';" 2>/dev/null
