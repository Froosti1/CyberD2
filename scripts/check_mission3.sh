#!/bin/bash
DB=/root/.local/share/cyberstrike/cyberstrike.db
ENG=/root/engagements/testaspnet.vulnweb.com
SID=ses_e1c888bd0ffenzbVASDAvUzvGX

echo "=== vulnerability table schema ==="
sqlite3 "$DB" ".schema vulnerability" 2>&1 | head -20
echo
echo "=== vulnerability rows (last 6) ==="
sqlite3 -header -column "$DB" "select substr(id,1,12) as id, substr(title,1,50) as title, severity, status, substr(created_at,1,19) as created from vulnerability order by created_at desc limit 6;" 2>&1
echo
echo "=== report_vulnerability error text ==="
sqlite3 "$DB" "select json_extract(data,'\$.state') from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability' limit 1;" | python3 -c "import sys,json;d=json.load(sys.stdin);print('status:',d.get('status'));print('output:',str(d.get('output'))[:800]);print('error:',str(d.get('error'))[:500])"
echo
echo "=== mission poc source ==="
cat "$ENG/exploits/mssql-blind-sqli-readnews/poc_mssql-blind-sqli-readnews.py"
echo
echo "=== run with rc ==="
timeout 120 python3 "$ENG/exploits/mssql-blind-sqli-readnews/poc_mssql-blind-sqli-readnews.py" ; echo "rc=$?"
