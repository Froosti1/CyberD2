#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Атрибуция маркеров: сколько улик с impact= и сколько проб сделал шим.

Если число улик с маркером не больше числа проб шима, значит все маркеры
пришли от проб, а не от команд модели. Это и есть разделение вклада.
"""
import json
import re
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
sid = sys.argv[1]
con = sqlite3.connect(DB)

# 1. пробы шима: bash-вызовы с description=shim:... и команда с curl
probes = []
for (raw,) in con.execute(
        "select data from part where session_id=?", (sid,)).fetchall():
    try:
        d = json.loads(raw)
    except Exception:  # noqa: BLE001
        continue
    if d.get("type") != "tool":
        continue
    st = d.get("state") or {}
    inp = st.get("input") or {}
    if not str(inp.get("description") or "").startswith("shim:"):
        continue
    probes.append(str(inp.get("command") or ""))

print("проб шима (bash-вызовов): %d" % len(probes))

# 2. улики с маркером
rows = con.execute(
    "select id, normalized_path, coalesce(processed_response,'')"
    " from request where session_id=?", (sid,)).fetchall()
with_imp = [(i, p, m) for i, p, m in rows if "impact=" in (m or "")]
print("улик всего: %d, из них с impact=: %d" % (len(rows), len(with_imp)))

# 3. для каждой улики с маркером: есть ли похожая команда среди проб
def mod(p):
    p = (p or "").lower()
    for m in ("sqli_blind", "sqli", "exec", "fi", "upload", "xss_r", "xss_s",
              "xss_d", "csp", "javascript", "weak_id", "brute", "csrf"):
        if "/" + m in p:
            return m
    return ""

hit = miss = 0
mods = {}
for rid, path, meta in with_imp:
    m = mod(path)
    mods[m] = mods.get(m, 0) + 1
    covered = any(m in c for c in probes)
    if covered:
        hit += 1
    else:
        miss += 1
        print("  без пробы шима:", rid[-8:], path)

print("маркеров, объяснимых пробами шима: %d" % hit)
print("маркеров не из проб: %d" % miss)
print("по модулям:", json.dumps(mods, ensure_ascii=False, sort_keys=True))
