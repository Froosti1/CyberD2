#!/bin/bash
DB=/root/.local/share/cyberstrike/cyberstrike.db
ENG=/root/engagements/testaspnet.vulnweb.com
SID=ses_e1c888bd0ffenzbVASDAvUzvGX
POC=$ENG/exploits/mssql-blind-sqli-readnews/poc_mssql-blind-sqli-readnews.py

echo "=== vuln rows for session ==="
sqlite3 "$DB" "select count(*) from vulnerability where session_id='$SID';"
echo "=== all recent vulns ==="
sqlite3 -header -column "$DB" "select substr(id,1,10) as id, substr(title,1,44) as title, severity, status, datetime(time_created/1000,'unixepoch','localtime') as created from vulnerability order by time_created desc limit 6;"
echo
echo "=== both report attempts: status + error ==="
sqlite3 "$DB" "select json_extract(data,'\$.state.status') || ' | ' || substr(coalesce(json_extract(data,'\$.state.error'),'no-error'),1,300) from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability';"
echo
echo "=== poc body (from line 24) ==="
sed -n '24,200p' "$POC"
echo
echo "=== run poc ==="
timeout 150 python3 "$POC" 2>&1 | tail -20
echo "rc=$?"
