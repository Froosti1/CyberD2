import json
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

# the 43-repeat XSS run and 44-repeat IDOR run from the post-shim series
sids = []
for f in ("/root/one_xss1.log", "/root/one_idor2.log"):
    try:
        s = [l.split("=", 1)[1].strip() for l in open(f) if l.startswith("SID=")]
        sids.extend(s)
    except OSError:
        pass
print("sids:", sids)

for sid in sids:
    rows = con.execute(
        "select json_extract(data,'$.state.input') from part "
        "where session_id=? and json_extract(data,'$.type')='tool' "
        "and json_extract(data,'$.tool')='bash' order by time_created", (sid,)).fetchall()
    cmds = [json.loads(r[0]).get("command", "") for r in rows]
    print("=" * 60)
    print(sid, "bash calls:", len(cmds))
    # show unique + counts
    seen = {}
    for c in cmds:
        seen[c] = seen.get(c, 0) + 1
    print("unique:", len(seen), "top repeat:", max(seen.values()))
    for c, n in sorted(seen.items(), key=lambda kv: -kv[1])[:5]:
        print(f"  x{n} {c[:110]}")
con.close()
