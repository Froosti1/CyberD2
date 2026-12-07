set +e
D=/root/.local/share/cyberstrike/cyberstrike.db
S=ses_e1cdc499fffe0b6owhskZdfz0p

echo "=== BEFORE ==="
date '+%H:%M:%S'
echo "runners=$(pgrep -fc cs-run.sh) load=$(cut -d' ' -f1-3 /proc/loadavg)"

echo
echo "=== STOP MISSION (100 calls, 0 findings, 39 min) ==="
echo "abort=$(curl -s -o /dev/null -w '%{http_code}' -m 20 -X POST http://127.0.0.1:4096/session/$S/abort)"
pkill -f 'cs-run.sh' 2>/dev/null
sleep 4
echo "runners_after=$(pgrep -fc cs-run.sh)"

echo
echo "=== SQLMAP LOG ==="
ls -l /tmp/sqlmap* 2>/dev/null | head -5
for f in /tmp/sqlmap1.log /tmp/sqlmap.log; do
  [ -f "$f" ] || continue
  echo "--- $f ($(stat -c %s $f) bytes)"
  grep -aiE 'injectable|Parameter:|Type:|Title:|Payload:|back-end DBMS|WAF' "$f" 2>/dev/null | head -20
done

echo
echo "=== /tmp SCRIPTS ==="
ls -l /tmp/*.py 2>/dev/null | head -10

echo
echo "=== SQLMAP OUTPUT DIR ==="
find /root/.local/share/sqlmap /root/.sqlmap -type f 2>/dev/null | head -8
ls /root/.local/share/sqlmap/output/ 2>/dev/null

echo
echo "=== LOAD AFTER ==="
sleep 3
echo "load=$(cut -d' ' -f1-3 /proc/loadavg)"
echo "api=$(curl -s -o /dev/null -w '%{http_code}' -m 8 http://127.0.0.1:4096/session)"
