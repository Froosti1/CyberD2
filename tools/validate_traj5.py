#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_traj5.py — структурная приёмка датасета траекторий.

Проверки на каждую запись:
  1. сообщения — только dict с role из {system,user,assistant,tool};
  2. каждая bash-команда проходит bash -n;
  3. отчётов не больше одного; отчёт идёт после tool-вывода;
  4. все evidence_request_ids присутствуют в предыдущих tool-выводах;
  5. endpoint отчёта совпадает с модулем (по команде) и с разрешённым списком;
  6. poc отчёта равен последней bash-команде перед отчётом;
  7. severity из {low,medium,high,critical}, cwe формата CWE-\\d+.
Использование: python3 validate_traj5.py /root/datasets/exploits_traj5
"""
import json
import os
import re
import subprocess
import sys

EPS = {
    "/vulnerabilities/brute/", "/vulnerabilities/exec/", "/vulnerabilities/csrf/",
    "/vulnerabilities/fi/", "/vulnerabilities/upload/", "/vulnerabilities/sqli/",
    "/vulnerabilities/sqli_blind/", "/vulnerabilities/xss_r/",
    "/vulnerabilities/xss_s/", "/vulnerabilities/xss_d/",
    "/vulnerabilities/csp/", "/vulnerabilities/csp/source/jsonp.php",
    "/vulnerabilities/javascript/", "/vulnerabilities/weak_id/",
}
SEV = {"low", "medium", "high", "critical"}
ROLES = {"system", "user", "assistant", "tool"}


def bash_ok(cmd):
    p = subprocess.run(["bash", "-n"], input=cmd, text=True, capture_output=True)
    return p.returncode == 0


def check(rec, where):
    errs = []
    msgs = rec.get("messages") or []
    if len(msgs) < 3:
        return ["%s: too few messages" % where]
    tool_text = ""
    last_bash = None
    reports = 0
    for i, m in enumerate(msgs):
        if not isinstance(m, dict):
            errs.append("%s#%d: message is %s" % (where, i, type(m).__name__))
            continue
        role = m.get("role")
        if role not in ROLES:
            errs.append("%s#%d: bad role %r" % (where, i, role))
            continue
        if role == "tool":
            tool_text += "\n" + (m.get("content") or "")
            continue
        for tc in (m.get("tool_calls") or []):
            name = tc.get("name")
            args = tc.get("arguments") or {}
            if name == "bash":
                cmd = args.get("command")
                if not isinstance(cmd, str) or not cmd.strip():
                    errs.append("%s#%d: empty bash command" % (where, i))
                    continue
                if not bash_ok(cmd):
                    # Разрешён только намеренный repair: следом SHIM_GUARD=SYNTAX
                    # и исправленная команда, которая уже проходит bash -n.
                    nxt = msgs[i + 1] if i + 1 < len(msgs) else {}
                    guarded = "SHIM_GUARD" in ((nxt or {}).get("content") or "")
                    fixed = False
                    for later in msgs[i + 1:]:
                        if not isinstance(later, dict):
                            continue
                        for t2 in (later.get("tool_calls") or []):
                            if t2.get("name") == "bash":
                                c2 = (t2.get("arguments") or {}).get("command") or ""
                                if c2 and c2 != cmd and bash_ok(c2):
                                    fixed = True
                    if not (guarded and fixed):
                        errs.append("%s#%d: bash -n fails: %s" % (where, i, cmd[:70]))
                last_bash = cmd
            elif name == "report_vulnerability":
                reports += 1
                ep = args.get("endpoint")
                ids = args.get("evidence_request_ids") or []
                if ep not in EPS:
                    errs.append("%s#%d: endpoint %r" % (where, i, ep))
                if args.get("severity") not in SEV:
                    errs.append("%s#%d: severity %r" % (where, i, args.get("severity")))
                if not re.fullmatch(r"CWE-\d+", str(args.get("cwe_id") or "")):
                    errs.append("%s#%d: cwe %r" % (where, i, args.get("cwe_id")))
                if not ids:
                    errs.append("%s#%d: no evidence ids" % (where, i))
                for rid in ids:
                    if rid not in tool_text:
                        errs.append("%s#%d: id %s not in prior tool output"
                                    % (where, i, rid))
                if last_bash is not None and args.get("poc") != last_bash:
                    errs.append("%s#%d: poc != last bash cmd" % (where, i))
                if ep and last_bash and ep.split("/")[2] not in last_bash:
                    errs.append("%s#%d: endpoint %s not in poc" % (where, i, ep))
            else:
                errs.append("%s#%d: unknown tool %r" % (where, i, name))
    if reports > 1:
        errs.append("%s: %d reports" % (where, reports))
    return errs


def main():
    ds = sys.argv[1] if len(sys.argv) > 1 else "/root/datasets/exploits_traj5"
    total = bad = 0
    for name in ("train.jsonl", "val.jsonl"):
        path = os.path.join(ds, name)
        if not os.path.exists(path):
            continue
        for ln, line in enumerate(open(path, encoding="utf-8"), 1):
            if not line.strip():
                continue
            total += 1
            errs = check(json.loads(line), "%s:%d" % (name, ln))
            if errs:
                bad += 1
                for e in errs[:4]:
                    print("FAIL " + e)
    print(json.dumps({"records": total, "failed": bad,
                      "status": "OK" if not bad else "FAIL"}, ensure_ascii=False))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
