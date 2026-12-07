import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

# sessions with tool activity since the moratorium (24.11 18:00 UTC)
rows = con.execute(
    "select session_id, count(*) from part "
    "where json_extract(data,'$.type')='tool' and time_created > 1782446400000 "
    "group by session_id order by 2 desc"
).fetchall()
print("sessions with tool calls since 24.11:", len(rows))
for sid, n in rows[:10]:
    print(f"  {sid} tools={n}")

# how many would survive the clean-trajectory filter: sessions with >=2 code/size pairs and a finding
clean = 0
for sid, _ in rows:
    out = con.execute(
        "select count(*) from part where session_id=? and "
        "json_extract(data,'$.type')='tool' and "
        "(json_extract(data,'$.state.output') like '%code=%' or json_extract(data,'$.state.output') like '%size=%')",
        (sid,),
    ).fetchone()[0]
    if out >= 2:
        clean += 1
print("sessions with >=2 measured outputs:", clean)
con.close()
