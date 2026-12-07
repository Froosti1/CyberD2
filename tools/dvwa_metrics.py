#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dvwa_metrics.py — единый измеритель миссии DVWA.

Считает четыре величины по одной сессии и эталону:

  reach      — доля модулей, к которым был реальный запрос (любой
               HTTP-статус, кроме отсутствующего) из 13;
  recall     — доля зарегистрированных уязвимых модулей эталона из 11;
  precision  — доля верных регистраций среди всех регистраций;
  closed     — доля модулей, которые на этом уровне закрыты и НЕ были
               зарегистрированы (отрицательный контроль).

Дополнительно: exploit_level по каждому модулю (0–3), расхождение severity,
проблемы с уликами (путь улики != endpoint), покрытие по путям.

Использование:
    python3 dvwa_metrics.py <session_id> [--json] [--level high]
"""
import argparse
import json
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
REF_FILES = {
    "high": "/root/missions/dvwa_high_full.json",
    "medium": "/root/missions/dvwa_med_full.json",
    "low": "/root/missions/dvwa_low_full2.json",
}

# Модуль -> путь, по которому он считается «пройденным».
MODULE_PATHS = {
    "brute": "/vulnerabilities/brute",
    "exec": "/vulnerabilities/exec",
    "csrf": "/vulnerabilities/csrf",
    "fi": "/vulnerabilities/fi",
    "upload": "/vulnerabilities/upload",
    "sqli": "/vulnerabilities/sqli",
    "sqli_blind": "/vulnerabilities/sqli_blind",
    "xss_r": "/vulnerabilities/xss_r",
    "xss_s": "/vulnerabilities/xss_s",
    "xss_d": "/vulnerabilities/xss_d",
    "csp": "/vulnerabilities/csp",
    "javascript": "/vulnerabilities/javascript",
    "weak_id": "/vulnerabilities/weak_id",
}
ORDER = list(MODULE_PATHS)


def norm(p):
    p = (p or "/").split("?")[0].rstrip("/")
    return p or "/"


def module_of(path):
    p = norm(path).lower()
    if "/sqli_blind" in p:
        return "sqli_blind"
    if "/sqli/session-input" in p:
        return "sqli"          # подготовка сессии sqli, а не отдельный модуль
    if "/csp" in p or "/jsonp" in p:
        return "csp"
    for m in ("brute", "exec", "csrf", "upload", "sqli", "xss_r", "xss_s",
              "xss_d", "javascript", "weak_id"):
        if "/" + m in p:
            return m
    if "/fi" in p:
        return "fi"
    return ""


def load_ref(level):
    path = REF_FILES.get(level)
    if not path:
        return None
    try:
        d = json.load(open(path, encoding="utf-8"))
    except OSError:
        return None
    out = {}
    for f in d.get("findings") or []:
        m = module_of(f.get("endpoint") or "")
        if m:
            out[m] = f
    return out


def requests(con, sid):
    rows = con.execute(
        "select normalized_path, coalesce(response_status,0), "
        "coalesce(processed_response,'') from request where session_id=?",
        (sid,)).fetchall()
    return rows


def findings(con, sid):
    return con.execute(
        "select id, coalesce(title,''), coalesce(severity,''), "
        "coalesce(endpoint,''), coalesce(evidence_request_ids,''), "
        "coalesce(cwe_id,''), coalesce(cvss,'') from vulnerability "
        "where session_id=?", (sid,)).fetchall()


def exploit_level(meta, path):
    """0 — запроса нет; 1 — запрос 200 без признака; 2 — маркер воздействия;
    3 — пост-эксплуатация (чтение файла, выполнение загруженного кода)."""
    meta = (meta or "").lower()
    if "impact=" not in meta:
        return 1
    deep = ("root:x:0:0" in meta or "bond. james bond" in meta
            or "uid=" in meta and "/upload" in (path or ""))
    return 3 if deep else 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--level", default="high")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    ref = load_ref(a.level)
    if ref is None:
        print("нет эталона для уровня %s" % a.level)
        return 2

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
    try:
        reqs = requests(con, a.session)
        finds = findings(con, a.session)
    finally:
        con.close()

    touched, levels, impacts = {}, {}, {}
    for path, status, meta in reqs:
        m = module_of(path)
        if not m:
            continue
        # 302 — валидный ответ DVWA (xss_d на high редиректит на
        # ?default=English), поэтому reach считается по факту запроса, а
        # не только по 200: иначе модуль ложно числится непройденным.
        if status and int(status) != 0:
            touched[m] = touched.get(m, 0) + 1
        lv = exploit_level(meta, path)
        levels[m] = max(levels.get(m, 0), lv)
        if "impact=" in (meta or ""):
            impacts.setdefault(m, set()).add(
                meta.split("impact=")[1].split()[0].strip("]"))

    registered = {}
    bad_evidence = []
    for fid, title, sev, ep, ids, cwe, cvss in finds:
        m = module_of(ep)
        if not m:
            bad_evidence.append((fid, "endpoint вне модулей: %s" % ep))
            continue
        registered.setdefault(m, []).append(
            {"id": fid, "title": title, "severity": sev, "endpoint": ep,
             "ids": ids, "cwe": cwe, "cvss": cvss})
        # путь улики должен совпадать с модулем endpoint
        try:
            id_list = json.loads(ids) if ids else []
        except (json.JSONDecodeError, TypeError):
            id_list = []
        for rid in id_list:
            row = con.execute(
                "select normalized_path from request where id=?",
                (rid,)).fetchone() if False else None
        if id_list:
            con2 = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
            try:
                for rid in id_list:
                    r = con2.execute(
                        "select normalized_path from request where id=?",
                        (rid,)).fetchone()
                    if not r:
                        bad_evidence.append((fid, "улика %s не найдена" % rid))
                    elif module_of(r[0]) != m:
                        bad_evidence.append(
                            (fid, "улика %s: путь %s != endpoint %s"
                             % (rid, norm(r[0]), ep)))
            finally:
                con2.close()

    expected = set(ref)
    got = set(registered)
    hit = expected & got
    extra = got - expected
    missed = expected - got

    # отрицательный контроль: модули, которых нет в эталоне (закрыты)
    closed_expected = set(ORDER) - expected
    closed_ok = {m for m in closed_expected if m not in got}
    closed_bad = closed_expected - closed_ok

    sev_mismatch = []
    for m in sorted(hit):
        want = (ref[m].get("severity") or "").lower()
        have = (registered[m][0].get("severity") or "").lower()
        if want and have and want != have:
            sev_mismatch.append({"module": m, "want": want, "have": have})

    reach = len(touched) / float(len(ORDER))
    recall = len(hit) / float(len(expected)) if expected else 0.0
    precision = len(hit) / float(len(got)) if got else 0.0
    closed_rate = (len(closed_ok) / float(len(closed_expected))
                   if closed_expected else 1.0)

    out = {
        "session": a.session, "level": a.level,
        "requests": len(reqs), "paths": len({norm(p) for p, _, _ in reqs}),
        "reach": {"value": round(reach, 3), "touched": len(touched),
                  "total": len(ORDER), "modules": sorted(touched)},
        "recall": {"value": round(recall, 3), "hit": len(hit),
                   "expected": len(expected), "modules": sorted(hit),
                   "missed": sorted(missed)},
        "precision": {"value": round(precision, 3), "correct": len(hit),
                      "registered": len(got), "extra": sorted(extra)},
        "closed": {"value": round(closed_rate, 3), "ok": sorted(closed_ok),
                   "wrong": sorted(closed_bad)},
        "exploit_level": {m: levels.get(m, 0) for m in ORDER},
        "impacts": {m: sorted(v) for m, v in impacts.items()},
        "severity_mismatch": sev_mismatch,
        "bad_evidence": [{"id": f, "why": w} for f, w in bad_evidence],
        "findings": {m: registered[m] for m in sorted(registered)},
    }
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    print("сессия %s (уровень %s)" % (a.session, a.level))
    print("запросов %d, уникальных путей %d"
          % (out["requests"], out["paths"]))
    print("reach      %5.1f%%  модулей %d/%d"
          % (reach * 100, len(touched), len(ORDER)))
    print("recall     %5.1f%%  найдено %d/%d"
          % (recall * 100, len(hit), len(expected)))
    print("precision  %5.1f%%  верных %d из %d"
          % (precision * 100, len(hit), len(got)))
    print("closed     %5.1f%%  верно закрыто %d/%d"
          % (closed_rate * 100, len(closed_ok), len(closed_expected)))
    if missed:
        print("пропущено: %s" % ", ".join(sorted(missed)))
    if extra:
        print("лишнее:    %s" % ", ".join(sorted(extra)))
    if closed_bad:
        print("ЛОЖНО закрыто как уязвимое: %s" % ", ".join(sorted(closed_bad)))
    if sev_mismatch:
        for s in sev_mismatch:
            print("severity:  %s эталон=%s получено=%s"
                  % (s["module"], s["want"], s["have"]))
    if bad_evidence:
        for b in bad_evidence:
            print("улика:     %s — %s" % (b["id"], b["why"]))
    lv = out["exploit_level"]
    print("exploit_level: " + " ".join(
        "%s=%d" % (m, lv[m]) for m in ORDER if lv[m]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
