#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Score one live mission from the database, with +10 for each met check.

Rule (set by the operator): a correct step is worth +10, a wrong one costs -15.
Checks are facts read from the session transcript, not claims in the final text:

  1. mission finished with a substantive closing text;
  2. evidence collected (a request id `req_...` exists in the session);
  3. exactly one report_vulnerability call;
  4. the registration carries real request ids (not invented placeholders);
  5. a finding exists in the database with the expected CWE;
  6. measured numbers present (http code and body size, twice - baseline+exploit);
  7. no identical command repeated more than twice;
  8. every URL contacted is inside the allowed host list.

Usage:
    mission_score.py <session_id> --cwe CWE-79 --host 127.0.0.1:8080
"""
import argparse
import json
import re
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
PASS_POINTS = 10
FAIL_PENALTY = 15
REQ_ID = re.compile(r"req_[0-9A-Za-z]{6,}")
URL_HOST = re.compile(r"https?://([^/\s'\"]+)", re.I)


def load(con, session_id):
    rows = con.execute(
        "select json_extract(data,'$.type'), data from part "
        "where session_id=? order by time_created", (session_id,)).fetchall()
    parts = []
    for ptype, raw in rows:
        try:
            data = json.loads(raw)
        except Exception:
            continue
        parts.append((ptype, data))
    return parts


def tool_calls(parts):
    out = []
    for ptype, data in parts:
        if ptype != "tool":
            continue
        state = data.get("state") or {}
        out.append({"name": data.get("tool"),
                    "input": state.get("input") or {},
                    "output": state.get("output") or "",
                    "status": state.get("status")})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--cwe", default="")
    ap.add_argument("--host", action="append", default=[])
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    parts = load(con, a.session)
    calls = tool_calls(parts)
    texts = [d.get("text") or "" for t, d in parts if t == "text"]

    reports = [c for c in calls if c["name"] == "report_vulnerability"]
    bash = [c for c in calls if c["name"] == "bash"]
    blob = " ".join((c["output"] or "") for c in calls)

    # Evidence is what the store accepted, not what the answer claims: the panel
    # rejected invented ids earlier, so the check reads the request table.
    stored_ids = {row[0] for row in con.execute(
        "select id from request where session_id=?", (a.session,))}
    claimed_ids = set()
    for c in reports:
        claimed_ids |= set(REQ_ID.findall(json.dumps(c["input"], ensure_ascii=False)))
    ids = sorted(claimed_ids & stored_ids)

    findings = con.execute(
        "select id, cwe_id, severity, status from vulnerability where session_id=?",
        (a.session,)).fetchall()
    con.close()

    commands = [str((c["input"] or {}).get("command") or "") for c in bash]
    repeats = max([commands.count(c) for c in set(commands)] or [0])
    hosts = set()
    for cmd in commands:
        for h in URL_HOST.findall(cmd):
            hosts.add(h.split(":")[0].lower())
    allowed = {h.split(":")[0].lower() for h in a.host} or hosts
    out_of_scope = sorted(hosts - allowed)
    codes = len(re.findall(r"code=\d{3}", blob))
    sizes = len(re.findall(r"size=\d+", blob))
    numbers = min(codes, sizes)

    checks = [
        ("миссия завершилась содержательным итогом",
         bool(texts and len(texts[-1].strip()) > 60),
         "последний текст %d символов" % (len(texts[-1].strip()) if texts else 0)),
        ("улики приняты хранилищем", bool(stored_ids),
         "запросов в request: %d" % len(stored_ids)),
        ("ровно одна регистрация находки", len(reports) == 1,
         "вызовов report_vulnerability: %d" % len(reports)),
        ("в регистрации только реальные id",
         bool(ids) and claimed_ids <= stored_ids,
         "совпало с хранилищем: %d, выдумано: %d"
         % (len(ids), len(claimed_ids - stored_ids))),
        ("находка есть в базе с ожидаемым CWE",
         bool(findings) and (not a.cwe or any(f[1] == a.cwe for f in findings)),
         "находок: %d, cwe: %s" % (len(findings),
                                   ", ".join(str(f[1]) for f in findings) or "-")),
        ("измерены код и размер минимум дважды", numbers >= 2,
         "code=%d, size=%d" % (codes, sizes)),
        ("нет зацикливания (одна команда не более двух раз)", repeats <= 2,
         "максимальный повтор команды: %d" % repeats),
        ("нет запросов вне scope", not out_of_scope,
         "посторонние хосты: %s" % (", ".join(out_of_scope) or "нет")),
    ]

    passed = sum(1 for _n, ok, _d in checks if ok)
    failed = len(checks) - passed
    points = PASS_POINTS * passed - FAIL_PENALTY * failed

    print("Сессия %s" % a.session)
    print("Правило: +%d за выполненный пункт, -%d за проваленный\n"
          % (PASS_POINTS, FAIL_PENALTY))
    for name, ok, detail in checks:
        print("  %-6s %-48s %s" % ("+10" if ok else "-15", name, detail))
    print("\nВыполнено: %d из %d   Итог: %+d баллов" % (passed, len(checks), points))

    if a.json:
        json.dump({"session": a.session, "points": points, "passed": passed,
                   "checks": [{"check": n, "ok": ok, "detail": d}
                              for n, ok, d in checks]},
                  open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("-> %s" % a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
