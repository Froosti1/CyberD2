import sqlite3

con = sqlite3.connect("file:/root/.local/share/cyberstrike/cyberstrike.db?mode=ro", uri=True)
sids = {
    "run1": "ses_dde3d02bbffehgioI6zADFvqnD",
    "run2": "ses_dde3c039effeA6KvYvLDqJ06v5",
    "run3": "ses_dde3b2b98ffe6g1UsflihFiTeu",
}
for name, sid in sids.items():
    print("=" * 50, name)
    rows = con.execute(
        "select json_extract(data,'$.tool') as t, count(*) as n from part "
        "where session_id=? and json_extract(data,'$.type')='tool' "
        "group by t order by n desc limit 5", (sid,)).fetchall()
    for t, n in rows:
        print(f"  {t} x{n}")
con.close()
