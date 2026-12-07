import json
import sqlite3

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
SIDS = [
    "ses_ddea08a74ffeZ7j8UTH86vwbhj",  # 4/8
    "ses_ddea1fef0ffevAZoybJ6tm0O8z",  # 8/8
    "ses_ddea45dfcffeu4Ka5IJvzpORSi",  # 3/8
]

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
for sid in SIDS:
    print("=" * 70)
    print("SID", sid)
    rows = con.execute(
        "select json_extract(data,'$.type'), data from part "
        "where session_id=? and json_extract(data,'$.type')='tool' "
        "order by time_created", (sid,)).fetchall()
    print("tool parts:", len(rows))
    for ptype, raw in rows:
        d = json.loads(raw)
        name = d.get("tool")
        state = d.get("state") or {}
        status = state.get("status")
        out = str(state.get("output") or "")
        # show timeout/error markers + registration/evidence calls
        if name in ("bash",):
            args = state.get("input") or {}
            cmd = str(args.get("command") or "")[:100]
            marker = "TIMEOUT" if ("timed out" in out or "exit 28" in out or "curl: (28)" in out) else ""
            print(f"  {name} [{status}] {cmd} {marker}")
        else:
            print(f"  {name} [{status}] out={out[:120]}")
    # evidence + findings
    reqs = con.execute("select count(*) from request where session_id=?", (sid,)).fetchone()[0]
    vulns = con.execute("select count(*) from vulnerability where session_id=?", (sid,)).fetchone()[0]
    print("requests in store:", reqs, "| findings:", vulns)
con.close()
