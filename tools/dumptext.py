import json
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
row = con.execute(
    "select data from part where session_id='ses_dda6706bcffeiZjwNrLJ52XjEN' "
    "and json_extract(data,'$.type')='text' order by time_created desc limit 1"
).fetchone()
con.close()
d = json.loads(row[0])
text = d.get("text") or ""
print("len:", len(text))
print(repr(text[:600]))
