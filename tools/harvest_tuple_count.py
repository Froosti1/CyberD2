#!/usr/bin/env python3
"""Пересчёт 41 реплея: есть ли report_vulnerability и req_ id."""
import json, glob, os, re

files = sorted(glob.glob('/root/datasets/harvest/harvest-*.jsonl'))
rows = []
for f in files:
    for ln in open(f, encoding='utf-8', errors='replace'):
        ln = ln.strip()
        if not ln:
            continue
        try:
            r = json.loads(ln)
        except Exception:
            continue
        blob = json.dumps(r, ensure_ascii=False)
        has_report = 'report_vulnerability' in blob
        has_req = bool(re.search(r'req_[A-Za-z0-9]{4,}', blob))
        rows.append((os.path.basename(f), has_report, has_req, len(blob)))

tot = len(rows)
tt = sum(1 for r in rows if r[1] and r[2])
ff = sum(1 for r in rows if not r[1] and not r[2])
ft = sum(1 for r in rows if not r[1] and r[2])
tf = sum(1 for r in rows if r[1] and not r[2])
print(f'total={tot} report={sum(1 for r in rows if r[1])} req={sum(1 for r in rows if r[2])}')
print(f'(report,req): TT={tt} FF={ff} FT={ft} TF={tf}')
print(f'usable_full_cycle(TT)={tt}')
