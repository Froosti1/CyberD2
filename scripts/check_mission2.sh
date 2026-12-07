#!/bin/bash
DB=/root/.local/share/cyberstrike/cyberstrike.db
ENG=/root/engagements/testaspnet.vulnweb.com
SID=ses_e1c888bd0ffenzbVASDAvUzvGX

echo "=== schema: finding-ish tables ==="
sqlite3 "$DB" ".tables" | tr ' ' '\n' | grep -i -E "find|vuln" 
echo
echo "=== report_vulnerability part shape ==="
sqlite3 "$DB" "select data from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability' limit 1;" | head -c 1200
echo
echo
echo "=== finding rows (last 5) ==="
sqlite3 "$DB" "select id, substr(title,1,60), severity, status, created_at from finding order by created_at desc limit 5;" 2>&1
echo
echo "=== notes ==="
cat "$ENG/exploits/mssql-blind-sqli-readnews/NOTES.md"
echo
echo "=== run the mission PoC ==="
cd "$ENG" && timeout 240 python3 "$ENG/exploits/mssql-blind-sqli-readnews/poc_mssql-blind-sqli-readnews.py" 2>&1 | tail -30
