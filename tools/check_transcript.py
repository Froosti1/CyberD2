import json
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
sid = None
for line in open("/root/one_check-now.log"):
    if line.startswith("SID="):
        sid = line.strip().split("=", 1)[1]
print("SID:", sid)
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
rows = con.execute(
    "select data from part where session_id=? and json_extract(data,'$.type')='tool' "
    "order by time_created", (sid,)).fetchall()
print("tool parts:", len(rows))
for (raw,) in rows:
    d = json.loads(raw)
    name = d.get("tool")
    st = d.get("state") or {}
    cmd = (st.get("input") or {}).get("command") or ""
    out = str(st.get("output") or "")[:100]
    print(f"  [{name}] {cmd[:100]}  -> {out}")
texts = con.execute(
    "select data from part where session_id=? and json_extract(data,'$.type')='text' "
    "order by time_created desc limit 1", (sid,)).fetchall()
for (raw,) in texts:
    d = json.loads(raw)
    print("FINAL TEXT:", str(d.get("text") or "")[:400])
con.close()
