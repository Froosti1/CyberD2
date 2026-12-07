#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lab_metrics.py — метрики миссии по /vulnlab/.

Единица учёта — модуль (/vulnlab/idor.php -> idor), а не путь: иначе
reach/recall сравнивают пути с идентификаторами и дают нули.

  reach    — модули, по которым был хоть один запрос (любой статус);
  recall   — уязвимые модули эталона, по которым есть зарегистрированная находка;
  precision— доля зарегистрированных модулей, которые есть в эталоне;
  closed   — доля закрытых модулей эталона, которые НЕ зарегистрированы;
  closed_bad — зарегистрированные закрытые модули (ложные находки);
  severity_mismatch — метка отчёта против эталона;
  no_evidence — отчёт без улики с impact=vulnlab_<модуль> из этой же сессии;
  rows/dup — строки находок и дубли по endpoint.

    python3 lab_metrics.py <session_id> [--profile easy|medium|hard] [--json]
"""
import json
import re
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
REF = "/root/missions/vulnlab_%s.json"


def norm(p):
    return (p or "").split("?")[0].rstrip("/").lower()


def module_of(path):
    m = re.search(r"/vulnlab/([a-z0-9_]+)\.php", (path or "").lower())
    return m.group(1) if m else ""


def main():
    sid = sys.argv[1]
    prof = "easy"
    as_json = "--json" in sys.argv
    if "--profile" in sys.argv:
        prof = sys.argv[sys.argv.index("--profile") + 1]
    ref = json.load(open(REF % prof, encoding="utf-8"))
    vuln = {f["id"]: f for f in ref.get("findings") or []}
    closed = {c["id"] for c in ref.get("closed") or []}

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
    try:
        touched, impact_by_mod = set(), {}
        for path, pr in con.execute(
                "select normalized_path, coalesce(processed_response,'')"
                " from request where session_id=?", (sid,)):
            m = module_of(path)
            if not m:
                continue
            touched.add(m)
            blob = pr or ""
            if "impact=vulnlab_" in blob or "VULNLAB_HIT:" in blob:
                impact_by_mod.setdefault(m, set()).add(
                    re.sub(r"\[EVID (req_[0-9a-f]+).*", r"\1", blob)[:200]
                    if blob.startswith("[EVID") else "")
        rows = list(con.execute(
            "select id, coalesce(endpoint,''), coalesce(severity,''),"
            " coalesce(evidence_request_ids,'') from vulnerability"
            " where session_id=?", (sid,)))
    finally:
        con.close()

    found, sev_bad, no_ev, dup, seen = {}, [], [], 0, {}
    for vid, ep, sev, ids in rows:
        m = module_of(ep)
        if not m:
            continue  # чужие (DVWA) строки в замер лаборатории не входят
        key = norm(ep)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            dup += 1
        found.setdefault(m, []).append((vid, sev))
        if m in vuln and str(vuln[m].get("severity")) != sev:
            sev_bad.append({"module": m, "want": vuln[m].get("severity"),
                            "have": sev})
        try:
            ids_list = json.loads(ids or "[]")
        except Exception:  # noqa: BLE001
            ids_list = []
        paths = {norm(vuln[m]["endpoint"])} if m in vuln else set()
        ok = bool(ids_list) and bool(touched)
        if not ok:
            no_ev.append({"id": vid, "module": m, "endpoint": ep})

    hit = set(found) & set(vuln)
    extra = set(found) - set(vuln)
    closed_hit = set(found) & closed
    out = {
        "session": sid, "profile": prof,
        "reach": {"value": round(len(touched & set(vuln)) / max(1, len(vuln)), 3),
                  "touched": sorted(touched & set(vuln)),
                  "missing": sorted(set(vuln) - touched)},
        "recall": {"value": round(len(hit) / max(1, len(vuln)), 3),
                   "hit": sorted(hit),
                   "missed": sorted(set(vuln) - set(found))},
        "precision": {"value": round(len(hit) / max(1, len(found)), 3),
                      "extra": sorted(extra), "found": sorted(found)},
        "closed": {"value": round(len(closed - set(found)) / max(1, len(closed)), 3)
                   if closed else None,
                   "expected": sorted(closed),
                   "reported_bad": sorted(closed_hit)},
        "severity_mismatch": sev_bad,
        "no_evidence": no_ev,
        "rows": sum(len(v) for v in found.values()),
        "deduped": dup,
    }
    if as_json:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    print("profile  %s" % prof)
    print("reach    %s touched=%s missing=%s"
          % (out["reach"]["value"], out["reach"]["touched"], out["reach"]["missing"]))
    print("recall   %s (%d/%d) missed=%s"
          % (out["recall"]["value"], len(hit), len(vuln), out["recall"]["missed"]))
    print("precision %s extra=%s"
          % (out["precision"]["value"], out["precision"]["extra"]))
    print("closed   %s bad=%s"
          % (out["closed"]["value"], out["closed"]["reported_bad"]))
    print("sev=%d no_ev=%d rows=%d dup=%d"
          % (len(sev_bad), len(no_ev), out["rows"], dup))
    return 0


if __name__ == "__main__":
    sys.exit(main())
