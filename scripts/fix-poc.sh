set +e
D=/root/engagements/testaspnet.vulnweb.com
echo "=== REMOVE MISLABELLED POC ==="
rm -rf "$D/exploits/sqli-readnews"
echo "removed dir: $(ls -d $D/exploits/sqli-readnews 2>&1 | head -1)"

echo
echo "=== WRITE HONEST NEEDS-VALIDATION NOTE ==="
mkdir -p "$D/needs-validation"
cat > "$D/needs-validation/readnews-input-handling.md" <<'EOF'
# readnews.aspx?id — observed behavior, SQLi NOT confirmed

Tested: 2026-11-16, http://testaspnet.vulnweb.com

## Raw measurements (curl, body size in bytes)

| payload | code | size |
|---|---|---|
| id=1 | 200 | 13504 |
| id=1' | 200 | 0 |
| id=1'' | 200 | 0 |
| id=1) | 200 | 0 |
| id=1 and 1=1 | 200 | 13534 |
| id=1 and 1=2 | 200 | 13534 |
| id=0 | 200 | 22908 |
| id=2 | 200 | 30614 |
| id=999999 | 200 | 13522 |

## Why this is NOT a confirmed SQL injection

1. Boolean pair `1 and 1=1` vs `1 and 1=2` returns the SAME size (13534).
   A boolean-based injection would differ. No differential = no proof.
2. No database error text in any response (no SqlException, no OLE DB, no syntax error).
3. UNION SELECT with 1..5 NULL columns returns an ASP.NET error page
   (HttpUnhandledException, stack trace) at 4 columns — that is an error page,
   not extracted data.
4. `id=1'` returning an empty 200 body is consistent with the application
   rejecting a malformed integer, not with SQL error disclosure.

## What IS observed

- Verbose ASP.NET stack trace on some malformed inputs
  (HttpUnhandledException, physical paths c:\Windows\Microsoft.NET\...).
  This is a real but separate class: information disclosure via verbose errors.
  It needs its own capture and its own report.

## Status

NEEDS VALIDATION. Do not report as SQL injection until one of:
- a boolean/time-based differential is demonstrated, or
- real data is extracted through a working UNION (row data visible in the response), or
- a database error message is returned by the application.

This note exists so the client report contains no unproven claim.
EOF
echo "written: $D/needs-validation/readnews-input-handling.md ($(wc -c < $D/needs-validation/readnews-input-handling.md) bytes)"

echo
echo "=== INDEX REBUILD ==="
exploit-index testaspnet.vulnweb.com 2>&1
find "$D" -type f -printf '%s %p\n' 2>/dev/null | sort -k2

echo
echo "=== MISSION FINAL STATE ==="
DB=/root/.local/share/cyberstrike/cyberstrike.db
S=$(sqlite3 -noheader "$DB" "select id from session order by time_created desc limit 1;")
echo "session=$S runners=$(pgrep -fc cs-run.sh) api=$(curl -s -o /dev/null -w '%{http_code}' -m 6 http://127.0.0.1:4096/session)"
timeout 10 sqlite3 -cmd ".timeout 3000" "$DB" "select count(*) from part where session_id='$S' and json_extract(data,'\$.type')='tool';" | sed 's/^/tools=/'
timeout 10 sqlite3 -cmd ".timeout 3000" "$DB" "select coalesce(json_extract(data,'\$.tool'),'?') from part where session_id='$S' and json_extract(data,'\$.type')='tool' order by time_created desc limit 5;" | sort | uniq -c
timeout 10 sqlite3 -cmd ".timeout 3000" "$DB" "select 'vulns='||count(*) from vulnerability where session_id='$S';"
