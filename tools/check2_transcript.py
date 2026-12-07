import json
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
sid = None
for line in open("/root/one_check2.log"):
    if line.startswith("SID="):
        sid = line.strip().split("=", 1)[1]
print("SID:", sid)
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
rows = con.execute(
    "select data from part where session_id=? and json_extract(data,'$.type')='tool' "
    "order by time_created limit 8", (sid,)).fetchall()
print("tool parts (first 8 of total):")
for (raw,) in rows:
    d = json.loads(raw)
    st = d.get("state") or {}
    cmd = (st.get("input") or {}).get("command") or ""
    print("  [bash]", cmd[:110])
n = con.execute("select count(*) from part where session_id=? and json_extract(data,'$.type')='tool'", (sid,)).fetchone()[0]
print("total tool parts:", n)
texts = con.execute(
    "select data from part where session_id=? and json_extract(data,'$.type')='text' "
    "order by time_created desc limit 2", (sid,)).fetchall()
for (raw,) in texts:
    d = json.loads(raw)
    print("TEXT:", str(d.get("text") or "")[:250])
con.close()
