import json
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
for sid in ("ses_ddea1fef0ffevAZoybJ6tm0O8z", "ses_dde4b007fffeM8q0uObfEU8Wk7"):
    print("=" * 60, sid[:16])
    rows = con.execute(
        "select data from message where session_id=? "
        "and json_extract(data,'$.role')='assistant' "
        "order by time_created desc limit 4", (sid,)).fetchall()
    for (raw,) in rows:
        d = json.loads(raw)
        content = d.get("content") or ""
        print(f"  content_len={len(content)} role={d.get('role')} text={content[:100]!r}")
con.close()
