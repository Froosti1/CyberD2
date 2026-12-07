#!/usr/bin/env python3
import json, re, sqlite3, sys
DB="/root/.local/share/cyberstrike/cyberstrike.db"
def cp(e):
    if not e: return ""
    m=re.search(r"(/[^\s]*)", e)
    return m.group(1) if m else ""
def base(p): return (p or "").split("?")[0].lower()
def main():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row
    rows=con.execute("select id,title,status,endpoint,evidence_request_ids from vulnerability where coalesce(duplicate_of,'')='' order by time_created").fetchall()
    bad=0
    for v in rows:
        try: ids=json.loads(v["evidence_request_ids"] or "[]")
        except Exception: ids=[]
        iss=[]; reqs=[]
        if not ids: iss.append("нет доказательств")
        for rid in ids:
            r=con.execute("select id,method,normalized_path,response_status from request where id=?",(rid,)).fetchone()
            if not r: iss.append("%s: запись отсутствует"%rid); continue
            reqs.append(dict(r))
            st=r["response_status"] or 0
            if not (200<=st<400): iss.append("%s: status %s не валидное доказательство"%(rid,st))
            if st==404: iss.append("%s: 404 принят за дифференциал"%rid)
            a=base(cp(v["endpoint"])); b=base(r["normalized_path"])
            if a and b and a.replace("/","") not in b.replace("/","") and b.replace("/","") not in a.replace("/",""):
                iss.append("%s: путь %s не совпадает с заявленным %s"%(rid,b,a))
        if len(reqs)>=2:
            ps={base(r["normalized_path"]) for r in reqs}
            if len(ps)>1: iss.append("ветки на разных путях: %s"%", ".join(sorted(ps)))
        if iss:
            bad+=1
            print("ПРОБЛЕМА  %s [%s] %s"%(v["id"],v["status"],(v["title"] or "")[:56]))
            for i in dict.fromkeys(iss): print("          - "+i)
    print()
    print("уникальных находок: %d, с проблемами: %d"%(len(rows),bad))
    return 1 if bad else 0
sys.exit(main())
