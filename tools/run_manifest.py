#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_manifest.py — манифест прогона миссии (этап 4).

Фиксирует всё, без чего результат нельзя воспроизвести и сравнить:
  * модель и тег;
  * промпт миссии: путь, sha256, размер;
  * scope;
  * шим: sha256 и размер;
  * обёртку улик и демон: sha256;
  * датасет, на котором учили модель (если известен);
  * сессию, время старта/финиша, длительность;
  * метрики dvwa_metrics (reach/recall/precision/closed/exploit_level).

Пишется в /root/manifests/<tag>-<session>.json и дублируется строкой в
/root/manifests/index.jsonl, чтобы серию прогонов можно было сравнивать
одним запросом.
"""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
OUT = "/root/manifests"
SHIM = "/opt/llm-shim/llm_shim.py"
CURL = "/usr/local/bin/curl"
DAEMON = "/usr/local/bin/evid_spool_daemon.py"
METRICS = "/root/dvwa_metrics.py"


def sha(path):
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return {"path": path, "sha256": h.hexdigest(),
                "size": os.path.getsize(path)}
    except OSError:
        return {"path": path, "sha256": None, "size": None}


def session_times(sid):
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
    try:
        row = con.execute(
            "select time_created, time_updated from session where id=?",
            (sid,)).fetchone()
        if not row:
            return {}
        created, updated = row
        req = con.execute(
            "select count(*), count(distinct normalized_path) from request "
            "where session_id=?", (sid,)).fetchone()
        vul = con.execute(
            "select count(*) from vulnerability where session_id=?",
            (sid,)).fetchone()[0]
        return {"time_created": created, "time_updated": updated,
                "duration_s": round((updated - created) / 1000.0, 1)
                if created and updated else None,
                "requests": req[0], "paths": req[1], "findings": vul}
    finally:
        con.close()


def metrics(sid, level):
    try:
        p = subprocess.run([sys.executable, METRICS, sid, "--level", level,
                            "--json"], capture_output=True, text=True,
                           timeout=120)
        if p.returncode == 0:
            return json.loads(p.stdout)
        return {"error": (p.stderr or "")[:300]}
    except Exception as exc:  # noqa: BLE001
        return {"error": repr(exc)[:300]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--prompt", default="")
    ap.add_argument("--scope", default="")
    ap.add_argument("--dataset", default="")
    ap.add_argument("--level", default="high")
    ap.add_argument("--note", default="")
    a = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    m = metrics(a.session, a.level)
    man = {
        "tag": a.tag, "session": a.session, "model": a.model,
        "level": a.level, "note": a.note,
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "prompt": sha(a.prompt) if a.prompt else None,
        "scope": sha(a.scope) if a.scope else None,
        "shim": sha(SHIM), "curl_wrapper": sha(CURL),
        "spool_daemon": sha(DAEMON),
        "dataset": sha(a.dataset) if a.dataset else None,
        "session_stats": session_times(a.session),
        "metrics": {
            "reach": (m.get("reach") or {}).get("value"),
            "recall": (m.get("recall") or {}).get("value"),
            "precision": (m.get("precision") or {}).get("value"),
            "closed": (m.get("closed") or {}).get("value"),
            "exploit_level": m.get("exploit_level"),
            "severity_mismatch": m.get("severity_mismatch"),
            "bad_evidence": m.get("bad_evidence"),
        },
    }
    path = os.path.join(OUT, "%s-%s.json" % (a.tag, a.session[-6:]))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, "index.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "tag": a.tag, "session": a.session, "model": a.model,
            "level": a.level, "built_at": man["built_at"],
            "shim": (man["shim"] or {}).get("sha256", "")[:12],
            "prompt": (man["prompt"] or {}).get("sha256", "")[:12],
            "reach": man["metrics"]["reach"],
            "recall": man["metrics"]["recall"],
            "precision": man["metrics"]["precision"],
            "closed": man["metrics"]["closed"],
            "requests": (man["session_stats"] or {}).get("requests"),
            "findings": (man["session_stats"] or {}).get("findings"),
        }, ensure_ascii=False) + "\n")
    print(json.dumps(man, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
