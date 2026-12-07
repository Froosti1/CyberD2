#!/bin/bash
DB=/root/.local/share/cyberstrike/cyberstrike.db
S=ses_e1a2fc110ffeWery2yH4MUX17x

echo "=== 1. wvsc PROCESSES ==="
ps -eo etimes,rss,cmd 2>/dev/null | grep '[w]vsc /scan' | cut -c1-150
echo "count: $(pgrep -c wvsc 2>/dev/null)"

echo
echo "=== 2. SCAN c3404c20 ==="
cd /root && timeout 90 python3 - <<'PY'
import sys
sys.path.insert(0, "/opt/axmcp")
import server
try:
    print(server.tool_scan_status({"scan_id": "c3404c20-2a80-4929-8a86-ea37d14f2ba4"})["text"])
except Exception as exc:
    print("err:", exc)
PY

echo
echo "=== 3. WONDERTECH VULNS ON INSTANCE ==="
cd /root && timeout 90 python3 - <<'PY'
import sys
sys.path.insert(0, "/opt/axmcp")
import server
code, data = server.ax_api("/api/v1/vulnerabilities?l=60")
vulns = data.get("vulnerabilities") or []
wt = [v for v in vulns if "wondertech" in (v.get("affects_url") or "").lower()]
print("total=%d  wondertech=%d" % (len(vulns), len(wt)))
for v in wt:
    print("  [%s] %s | %s | cvss=%s" % (v.get("severity"), (v.get("vt_name") or "")[:44],
                                        (v.get("affects_url") or "")[:56], v.get("cvss_score")))
PY

echo
echo "=== 4. MISSION: last 8 substantive text parts ==="
sqlite3 "$DB" "select substr(replace(json_extract(data,'\$.text'),char(10),' '),1,220) from part where session_id='$S' and json_extract(data,'\$.type')='text' and length(json_extract(data,'\$.text'))>60 order by time_created desc limit 8;"

echo
echo "=== 5. MISSION ACTIVITY (last part time) ==="
sqlite3 "$DB" "select datetime(max(time_created)/1000,'unixepoch','localtime') from part where session_id='$S';"
date '+now: %Y-%m-%d %H:%M:%S'

echo
echo "=== 6. RUNNER ==="
systemctl is-active mission-wt
tail -3 /root/mission-wt.log 2>/dev/null
