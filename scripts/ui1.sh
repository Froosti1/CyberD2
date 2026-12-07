#!/bin/bash
echo "=== 1. LOCATE UI BUNDLE ==="
F=$(find / -name 'index-x50gLlH2.js' -not -path '/proc/*' 2>/dev/null | head -1)
echo "bundle: ${F:-NOT FOUND}"
if [ -z "$F" ]; then
  echo "--- any index-*.js under likely web roots ---"
  find /root /opt /usr/lib/node_modules -name 'index-*.js' -path '*assets*' 2>/dev/null | head -10
fi

echo
echo "=== 2. hasReview SOURCE CONTEXT ==="
if [ -n "$F" ]; then
  python3 - "$F" <<'PY'
import re, sys
p = sys.argv[1]
s = open(p, encoding='utf-8', errors='replace').read()
print("bundle size: %d bytes" % len(s))
hits = [m.start() for m in re.finditer(r'hasReview', s)]
print("hasReview occurrences: %d" % len(hits))
for i in hits[:2]:
    print("\n--- around offset %d ---" % i)
    print(s[max(0, i - 800):i + 300].replace("\n", " "))
PY
fi

echo
echo "=== 3. SESSION TABLE SHAPE ==="
DB=/root/.local/share/cyberstrike/cyberstrike.db
sqlite3 "$DB" "pragma table_info(session);" 2>&1 | head -12
echo "--- newest sessions ---"
sqlite3 "$DB" "select id, datetime(time_created/1000,'unixepoch') from session order by time_created desc limit 5;" 2>&1

echo
echo "=== 4. DOES SESSION JSON CONTAIN review? ==="
sqlite3 "$DB" "select count(*) from session;" | sed 's/^/sessions_total=/'
sqlite3 "$DB" "select count(*) from session where instr(data,'\"review\"')=0;" | sed 's/^/sessions_without_review=/'
echo "--- newest session json ---"
sqlite3 "$DB" "select substr(data,1,500) from session order by time_created desc limit 1;" 2>&1
