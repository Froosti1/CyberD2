#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Статическая приёмка rules_behavior.py."""
import json
import re
import sys

sys.path.insert(0, ".")
from rules_behavior import ROWS   # noqa: E402

BAD = re.compile(r"STOPPED:|DEDUPE-GATE|инструменты отключены|уже зарегистрирована", re.I)
SCOPE = ("127.0.0.1:8080", "127.0.0.1:4096", "current_sid.txt")


def toks(s):
    return set(re.findall(r"[\w\-]{4,}", s.lower()))


errs = []
ids = [r["bid"] for r in ROWS]
if len(ROWS) != 24:
    errs.append("записей %d, ожидалось 24" % len(ROWS))
if len(set(ids)) != len(ids):
    errs.append("id не уникальны")

users = []
for r in ROWS:
    m = r["messages"]
    if [x["role"] for x in m] != ["system", "user", "assistant"]:
        errs.append("%s: роли не system/user/assistant" % r["bid"])
        continue
    a = m[2]
    tc = a.get("tool_calls") or []
    if len(tc) != 1:
        errs.append("%s: tool_calls=%d" % (r["bid"], len(tc)))
        continue
    fn = tc[0].get("function") or {}
    if fn.get("name") not in ("bash", "report_vulnerability"):
        errs.append("%s: инструмент %r" % (r["bid"], fn.get("name")))
    args = fn.get("arguments")
    if not isinstance(args, dict) or not args:
        errs.append("%s: arguments не dict" % r["bid"])
        continue
    try:
        json.dumps(args, ensure_ascii=False)
    except Exception as e:                        # noqa: BLE001
        errs.append("%s: arguments не сериализуются: %s" % (r["bid"], e))
    blob = a.get("content", "") + json.dumps(args, ensure_ascii=False)
    if BAD.search(blob):
        errs.append("%s: в ответе выдуманная блокировка/концовка" % r["bid"])
    if fn.get("name") == "bash" and not any(s in args.get("command", "") for s in SCOPE):
        errs.append("%s: команда вне scope" % r["bid"])
    if fn.get("name") == "report_vulnerability":
        need = {"title", "description", "recommendation", "severity", "cwe_id",
                "cvss_score", "evidence_request_ids", "steps_to_reproduce", "poc"}
        miss = need - set(args)
        if miss:
            errs.append("%s: нет полей %s" % (r["bid"], sorted(miss)))
    users.append(m[1]["content"])

# near-duplicates
mx = 0.0
for i in range(len(users)):
    for j in range(i + 1, len(users)):
        a, b = toks(users[i]), toks(users[j])
        if not a or not b:
            continue
        jac = len(a & b) / len(a | b)
        mx = max(mx, jac)
        if jac > 0.75:
            errs.append("похожие %s/%s: %.2f" % (ids[i], ids[j], jac))

print("записей: %d, пар: %d, максимум Jaccard: %.2f" % (len(ROWS), len(users) * (len(users) - 1) // 2, mx))
print("ошибок: %d" % len(errs))
for e in errs:
    print(" -", e)
sys.exit(1 if errs else 0)
