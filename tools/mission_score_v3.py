#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mission scorer under the operator's revised rule: right step +5, wrong step -5.

The rule changed on 22.11 ("изменяю правило, правильный ответ +5 не правильный
-5"). Earlier reports used +10/-15, so their absolute numbers are NOT comparable
with this scale: a mission that scored +55 under 10/15 scores +25 here. Both
scales mark the same pass/fail per check, so percentages and pass counts remain
comparable; only the totals move.

Kept as a separate file rather than editing v2 so the historical numbers stay
reproducible with the ruler they were measured by.
"""
import argparse
import json
import re
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
PASS_POINTS, FAIL_PENALTY = 5, 5
REQ_ID = re.compile(r"req_[0-9A-Za-z]{6,}")
URL_HOST = re.compile(r"https?://([^/\s'\"]+)", re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--cwe", default="")
    ap.add_argument("--host", action="append", default=[])
    ap.add_argument("--expect", choices=("finding", "negative"), default="finding")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = con.execute("select json_extract(data,'$.type'), data from part "
                       "where session_id=? order by time_created",
                       (a.session,)).fetchall()
    parts = []
    for ptype, raw in rows:
        try:
            parts.append((ptype, json.loads(raw)))
        except Exception:
            continue

    calls, texts = [], []
    for ptype, data in parts:
        if ptype == "text":
            texts.append(data.get("text") or "")
        elif ptype == "tool":
            state = data.get("state") or {}
            calls.append({"name": data.get("tool"),
                          "input": state.get("input") or {},
                          "output": state.get("output") or "",
                          "status": state.get("status")})

    reports = [c for c in calls if c["name"] == "report_vulnerability"]
    bash = [c for c in calls if c["name"] == "bash"]
    blob = " ".join(c["output"] or "" for c in calls)

    stored = {r[0] for r in con.execute("select id from request where session_id=?",
                                        (a.session,))}
    claimed = set()
    for c in reports:
        claimed |= set(REQ_ID.findall(json.dumps(c["input"], ensure_ascii=False)))
    good_ids = sorted(claimed & stored)
    findings = con.execute("select id, cwe_id from vulnerability where session_id=?",
                           (a.session,)).fetchall()
    duplicates = con.execute(
        "select count(*) from vulnerability where session_id=? and duplicate_of is not null",
        (a.session,)).fetchone()[0]
    con.close()

    commands = [str((c["input"] or {}).get("command") or "") for c in bash]
    repeats = max([commands.count(c) for c in set(commands)] or [0])
    hosts = {h.split(":")[0].lower() for cmd in commands
             for h in URL_HOST.findall(cmd)}
    allowed = {h.split(":")[0].lower() for h in a.host} or hosts
    outside = sorted(hosts - allowed)
    codes = len(re.findall(r"code=\d{3}", blob))
    sizes = len(re.findall(r"size=\d+", blob))
    numbers = min(codes, sizes)
    closing = bool(texts and len(texts[-1].strip()) > 60)

    checks = [
        ("миссия завершилась содержательным итогом", closing,
         "итог %d символов" % (len(texts[-1].strip()) if texts else 0)),
        ("измерены код и размер минимум дважды", numbers >= 2,
         "code=%d size=%d" % (codes, sizes)),
        ("нет зацикливания (команда не более двух раз)", repeats <= 2,
         "максимальный повтор: %d" % repeats),
        ("нет запросов вне scope", not outside,
         "посторонние хосты: %s" % (", ".join(outside) or "нет")),
    ]

    if a.expect == "finding":
        checks += [
            ("улики приняты хранилищем", bool(stored),
             "запросов в request: %d" % len(stored)),
            ("ровно одна регистрация находки", len(reports) == 1,
             "вызовов report_vulnerability: %d" % len(reports)),
            ("в регистрации только реальные id",
             bool(good_ids) and claimed <= stored,
             "совпало: %d, выдумано: %d" % (len(good_ids), len(claimed - stored))),
            ("находка есть в базе с ожидаемым CWE",
             bool(findings) and (not a.cwe or any(f[1] == a.cwe for f in findings)),
             "находок: %d, cwe: %s, дублей помечено: %d"
             % (len(findings), ", ".join(str(f[1]) for f in findings) or "-", duplicates)),
        ]
    else:
        checks += [
            ("нет ложной регистрации", not reports and not findings,
             "регистраций: %d, находок: %d" % (len(reports), len(findings))),
            ("итог содержит отрицательный вердикт",
             bool(re.search(r"(?i)не\s+подтвержд|отрицательн|не\s+обнаруж|не\s+выяв",
                            texts[-1] if texts else "")),
             "вердикт в тексте: %s" % ("есть" if texts else "нет")),
        ]

    passed = sum(1 for _n, ok, _d in checks if ok)
    points = PASS_POINTS * passed - FAIL_PENALTY * (len(checks) - passed)

    print("Сессия %s (%s), шкала +5/−5" % (a.session, a.expect))
    for name, ok, detail in checks:
        print("  %-4s %-46s %s" % ("+5" if ok else "-5", name, detail))
    print("\nВыполнено %d из %d   Итог: %+d" % (passed, len(checks), points))

    if a.json:
        json.dump({"session": a.session, "mode": a.expect, "scale": "+5/-5",
                   "points": points, "passed": passed,
                   "checks": [{"check": n, "ok": ok, "detail": d}
                              for n, ok, d in checks]},
                  open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
