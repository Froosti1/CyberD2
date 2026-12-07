#!/bin/bash
DB=/root/.local/share/cyberstrike/cyberstrike.db

echo "=== 1. NEWEST SESSIONS: full row metadata ==="
sqlite3 -header -column "$DB" "select substr(id,1,20) as id, substr(project_id,1,18) as project,
  substr(parent_id,1,18) as parent, substr(title,1,26) as title, version,
  summary_files, summary_additions, summary_deletions
  from session order by time_created desc limit 8;" 2>&1

echo
echo "=== 2. PROJECTS ==="
sqlite3 -header -column "$DB" "select substr(id,1,20) as id, substr(worktree,1,40) as worktree from project;" 2>&1 | head -10

echo
echo "=== 3. DO SESSIONS POINT AT MISSING PROJECTS? ==="
sqlite3 "$DB" "select count(*) from session s left join project p on p.id=s.project_id where p.id is null;" \
  | sed 's/^/sessions_with_missing_project=/'
sqlite3 "$DB" "select substr(s.id,1,22)||' -> project '||substr(s.project_id,1,18) from session s
  left join project p on p.id=s.project_id where p.id is null order by s.time_created desc limit 5;" 2>&1

echo
echo "=== 4. session_message / part integrity for newest session ==="
NEW=$(sqlite3 "$DB" "select id from session order by time_created desc limit 1;")
echo "newest session: $NEW"
sqlite3 "$DB" "select count(*) from part where session_id='$NEW';" | sed 's/^/parts=/'
sqlite3 "$DB" "select count(*) from message where session_id='$NEW';" | sed 's/^/messages=/' 2>/dev/null

echo
echo "=== 5. SESSIONS WITH ZERO PARTS (UI may render them) ==="
sqlite3 "$DB" "select count(*) from session s where not exists (select 1 from part p where p.session_id=s.id);" \
  | sed 's/^/empty_sessions=/'
