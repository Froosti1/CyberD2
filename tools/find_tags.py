import json
import re
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
row = con.execute(
    "select data from part where session_id='ses_dda6706bcffeiZjwNrLJ52XjEN' "
    "and json_extract(data,'$.type')='text' order by time_created desc limit 1"
).fetchone()
con.close()
text = str(json.loads(row[0]).get("text") or "")
text = re.sub(r"<[/]?think(?:>|[^>]*>)", " ", text)
text = "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")[:4000]
text = " ".join(text.split())
print("sanitized len:", len(text))
for m in re.finditer(r"<[^>\s]*>?", text):
    s = max(0, m.start() - 40)
    print("TAG:", repr(text[s:m.end() + 20]))
