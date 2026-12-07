#!/bin/bash
SID=ses_e1c888bd0ffenzbVASDAvUzvGX
DB=/root/.local/share/cyberstrike/cyberstrike.db
ENG=/root/engagements/testaspnet.vulnweb.com

echo "=== findings in DB for this session ==="
sqlite3 "$DB" "select json_extract(data,'\$.title') || ' | sev=' || json_extract(data,'\$.severity') || ' | status=' || json_extract(data,'\$.status') || ' | ep=' || coalesce(json_extract(data,'\$.endpoint'),'-') from part where session_id='$SID' and json_extract(data,'\$.tool')='report_vulnerability';"

echo
echo "=== newest findings table (any session) ==="
sqlite3 "$DB" "select id || ' | ' || substr(json_extract(data,'\$.title'),1,70) || ' | ' || json_extract(data,'\$.severity') || ' | ' || json_extract(data,'\$.status') from part where json_extract(data,'\$.tool')='report_vulnerability' order by time_created desc limit 6;" 2>&1

echo
echo "=== engagement tree ==="
find "$ENG" -type f -printf '%10s  %p\n' | sort -k2

echo
echo "=== EXPLOIT-INDEX.md ==="
cat "$ENG/EXPLOIT-INDEX.md"

echo
echo "=== REPORT.md grep ==="
grep -n -i -E "acublog|acunetix|admin|comments|news|users|13748|13504|0 ?B|WAITFOR|3\.76|6\.65" "$ENG/REPORT.md" | head -30

echo
echo "=== poc files ==="
for f in $(find "$ENG/exploits" -type f -name "poc_*"); do echo "--- $f"; head -25 "$f"; echo; done
