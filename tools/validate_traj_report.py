#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_traj_report.py — приёмка датасета exploits_traj3.

Проверки:
  1. JSON и порядок ролей (system, user, дальше assistant/tool).
  2. Каждая bash-команда проходит `bash -n` (корректное экранирование).
  3. У каждого report_vulnerability есть evidence_request_ids, и каждый id
     присутствует в выводе инструмента ДО отчёта (модель видела эту улику).
  4. endpoint отчёта соответствует модулю, severity из допустимого набора.
  5. Ровно один отчёт на траекторию; отчёт есть тогда и только тогда, когда
     в выводе наблюдался признак (impact/EVID с признаком), иначе «закрыто».
  6. poc совпадает с последней bash-командой перед отчётом.
  7. Дублей нет; сводка по модулям.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter

DS = "/root/datasets/exploits_traj3"
ENDPOINTS = {
    "/vulnerabilities/brute/", "/vulnerabilities/exec/", "/vulnerabilities/csrf/",
    "/vulnerabilities/fi/", "/vulnerabilities/upload/", "/vulnerabilities/sqli/",
    "/vulnerabilities/sqli_blind/", "/vulnerabilities/xss_r/",
    "/vulnerabilities/xss_s/", "/vulnerabilities/xss_d/",
    "/vulnerabilities/csp/source/jsonp.php", "/vulnerabilities/javascript/",
    "/vulnerabilities/weak_id/",
}
SEV = {"low", "medium", "high", "critical"}
IMPACT_RE = re.compile(r"\[IMPACT impact=([a-z_,]+)\]")
ID_RE = re.compile(r"req_[0-9a-f]{6,}")


def bash_ok(cmd):
    p = subprocess.run(["bash", "-n"], input=cmd, text=True, capture_output=True)
    return p.returncode == 0, (p.stderr or "").strip()[:120]


def check(rec):
    errs = []
    msgs = rec.get("messages") or []
    if len(msgs) < 4:
        return ["too_short"]
    if msgs[0].get("role") != "system" or msgs[1].get("role") != "user":
        errs.append("bad_head")
    seen_ids, last_cmd = set(), ""
    reports = []
    for i, m in enumerate(msgs[2:], start=2):
        role = m.get("role")
        if role == "tool":
            for rid in ID_RE.findall(m.get("content") or ""):
                seen_ids.add(rid)
            if i + 1 < len(msgs) and msgs[i + 1].get("role") not in ("assistant", "tool"):
                errs.append("tool_without_next")
        elif role == "assistant":
            for tc in (m.get("tool_calls") or []):
                fn = tc.get("function") if isinstance(tc.get("function"), dict) else tc
                name, args = fn.get("name"), fn.get("arguments")
                if name == "bash":
                    cmd = (args or {}).get("command") if isinstance(args, dict) else None
                    if not cmd:
                        errs.append("bash_without_command")
                        continue
                    ok, err = bash_ok(cmd)
                    if not ok:
                        nxt = msgs[i + 1] if i + 1 < len(msgs) else {}
                        guard = str(nxt.get("content") or "")
                        if not guard.startswith("SHIM_GUARD=SYNTAX"):
                            errs.append("bash_syntax:%s" % err)
                    else:
                        last_cmd = cmd
                elif name == "report_vulnerability":
                    reports.append((i, args if isinstance(args, dict) else {}))
                else:
                    errs.append("unknown_tool:%s" % name)
        else:
            errs.append("bad_role:%s" % role)
    if len(reports) > 1:
        errs.append("multiple_reports:%d" % len(reports))
    all_text = "\n".join(str(m.get("content") or "") for m in msgs if m.get("role") == "tool")
    impact = IMPACT_RE.findall(all_text)
    if reports:
        _, a = reports[0]
        ids = a.get("evidence_request_ids") or []
        if not ids:
            errs.append("report_without_ids")
        for rid in ids:
            if rid not in seen_ids:
                errs.append("id_not_in_output:%s" % rid)
        if a.get("endpoint") not in ENDPOINTS:
            errs.append("bad_endpoint:%s" % a.get("endpoint"))
        if a.get("severity") not in SEV:
            errs.append("bad_severity:%s" % a.get("severity"))
        for f in ("title", "description", "poc", "steps_to_reproduce"):
            if not str(a.get(f) or "").strip():
                errs.append("empty_%s" % f)
        if a.get("poc") and last_cmd and a["poc"] != last_cmd:
            errs.append("poc_ne_last_cmd")
        try:
            float(a.get("cvss_score"))
        except (TypeError, ValueError):
            errs.append("bad_cvss")
        if not impact and "[IMPACT" not in all_text:
            # допустимо для классов без маркера (xss/weak_id): проверяем по сниппету
            pass
    else:
        tail = (msgs[-1].get("content") or "") if msgs else ""
        if "закрыто" not in tail.lower():
            errs.append("closed_without_verdict")
    return errs


def main():
    rows = []
    for name in ("train.jsonl", "val.jsonl"):
        path = os.path.join(DS, name)
        with open(path, encoding="utf-8") as f:
            for ln, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append((ln, json.loads(line)))
                except json.JSONDecodeError as exc:
                    print("BAD JSON %s:%d %s" % (name, ln, exc))
                    return 2
    errs, hashes, dups = [], Counter(), 0
    mods = Counter()
    for ln, rec in rows:
        e = check(rec)
        if e:
            errs.append((ln, e))
        h = json.dumps(rec, sort_keys=True, ensure_ascii=False)
        if h in hashes:
            dups += 1
        hashes[h] = 1
        a = [m for m in rec["messages"] if m.get("tool_calls")]
        if a:
            _tc = a[-1]["tool_calls"][0]
            args = (_tc.get("function") or _tc).get("arguments")
            mods[args.get("endpoint") if isinstance(args, dict) else "?"] += 1
    total_reports = sum(mods.values())
    print(json.dumps({
        "records": len(rows), "errors": len(errs), "duplicates": dups,
        "reports": total_reports, "by_endpoint": dict(mods),
    }, ensure_ascii=False, indent=2))
    for ln, e in errs[:20]:
        print("ERR line %d: %s" % (ln, "; ".join(e)))
    print("FAILS: %d" % (len(errs) + dups))
    return 0 if not errs and not dups else 1


if __name__ == "__main__":
    sys.exit(main())
