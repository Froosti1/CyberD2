#!/bin/bash
# show_finding.sh <session_id> — что именно зарегистрировано и какие улики.
set -u
S="${1:?usage: show_finding.sh <session_id>}"
DB=/root/.local/share/cyberstrike/cyberstrike.db
echo "=== vulnerability ==="
sqlite3 -line "$DB" "select id,title,severity,cwe_id,cvss,status,evidence_request_ids,time_created from vulnerability where session_id='$S';" 2>&1 | head -40
echo "=== tool args (evidence_request_ids) ==="
sqlite3 "$DB" "select json_extract(data,'\$.state.input.evidence_request_ids') from part where session_id='$S' and json_extract(data,'\$.tool')='report_vulnerability';" 2>&1 | head -5
echo "=== requests in session ==="
sqlite3 "$DB" "select id,method,host,normalized_path,response_status,response_size from request where session_id='$S' order by time_created desc limit 6;" 2>&1 | head -10
echo "=== evidence link table? ==="
sqlite3 "$DB" ".tables" 2>&1 | tr ' ' '\n' | grep -iE "evidence|vulnerab|request" | head -10
