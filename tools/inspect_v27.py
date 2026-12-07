#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Side-by-side answer comparison for two frozen benchmark files."""
import json
import sys

V27 = "/root/evidence/frozen1024/frozen_glm-4.7-flash-ft_v27.json"
V26 = "/root/evidence/frozen1024/frozen_glm-4.7-flash-ft_v26.json"
IDS = ["K1", "K2", "K3", "H2", "T1"]


def load(path):
    try:
        data = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        return None
    out = {}
    for run in data.get("all_runs") or []:
        for t in run:
            out.setdefault(t["id"], []).append(t)
    return out


v27, v26 = load(V27), load(V26)
print("v26 file:", "yes" if v26 else "no")
for tid in IDS:
    print("=" * 74)
    a = (v27.get(tid) or [{}])[0]
    print("v27 %s pass=%s chars=%s empty=%s"
          % (tid, a.get("pass"), a.get("chars"), a.get("content_empty")))
    print("  %r" % (a.get("content") or "")[:600])
    if v26 and tid in v26:
        b = v26[tid][0]
        print("v26 %s pass=%s chars=%s" % (tid, b.get("pass"), b.get("chars")))
        print("  %r" % (b.get("content") or "")[:300])
