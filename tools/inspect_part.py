import json
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
rows = con.execute(
    "select data from part where session_id='ses_ddea1fef0ffevAZoybJ6tm0O8z' "
    "and json_extract(data,'$.type')='text' order by time_created desc limit 2"
).fetchall()
for (raw,) in rows:
    d = json.loads(raw)
    print("keys:", list(d.keys()))
    print(str(d)[:300])
    print("---")
con.close()
