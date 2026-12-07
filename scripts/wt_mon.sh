#!/bin/bash
DB=/root/.local/share/cyberstrike/cyberstrike.db
S="${1:-ses_e1a2fc110ffeWery2yH4MUX17x}"

echo "=== STATE $(date -u +%H:%M:%SZ) ==="
systemctl is-active mission-wt
echo "parts: $(sqlite3 "$DB" "select count(*) from part where session_id='$S';")"

echo
echo "=== TOOL CALLS ==="
sqlite3 "$DB" "select coalesce(json_extract(data,'\$.tool'),'text')||' x'||count(*) from part where session_id='$S' group by json_extract(data,'\$.tool') order by count(*) desc limit 12;"

echo
echo "=== LAST 6 CALLS ==="
sqlite3 "$DB" "select substr(json_extract(data,'\$.tool')||' | '||replace(coalesce(json_extract(data,'\$.state.input'),json_extract(data,'\$.text'),''),char(10),' '),1,130) from part where session_id='$S' and json_extract(data,'\$.type') in ('tool','text') order by time_created desc limit 6;"

echo
echo "=== ACUNETIX SCANS (panel) ==="
cd /root && timeout 60 python3 -c "
import sys; sys.path.insert(0,'/opt/axmcp'); import server
try:
    print(server.tool_scan_status({'scan_id': server.ax_api('/api/v1/scans?l=1')[1]['scans'][0]['scan_id']})['text'])
except Exception as e:
    print('scan status err:', e)
" 2>&1 | head -10

echo
echo "=== MISSION FINDINGS ==="
sqlite3 "$DB" "select substr(json_extract(data,'\$.title'),1,70) from part where session_id='$S' and json_extract(data,'\$.tool')='report_vulnerability';" 2>&1 | head -8
echo "(count: $(sqlite3 "$DB" "select count(*) from part where session_id='$S' and json_extract(data,'\$.tool')='report_vulnerability';"))"
