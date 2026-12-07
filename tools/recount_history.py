#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""recount_history.py — пересчёт прошлых прогонов едиными метриками (этап 3).

Берёт сессии из базы, определяет модель по сообщениям/частям и считает
reach/recall/precision/closed тем же кодом, что и новые прогоны. Нужен,
чтобы сравнивать v26/v46/v47/v48/v49 на одной шкале, а не по разным
самодельным приборам.

    python3 recount_history.py [--min-requests 5] [--json out.json]
"""
import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
METRICS = "/root/dvwa_metrics.py"
MODEL_RE = re.compile(r"glm-[\w.\-]+:v?\w+|qwen[\w.\-:]*|claude[\w.\-]*")


def sessions(con, min_req):
    return con.execute(
        "select s.id, count(r.id) req, count(distinct r.normalized_path) paths "
        "from session s join request r on r.session_id=s.id "
        "group by s.id having req >= ? order by req desc", (min_req,)).fetchall()


def model_of(con, sid):
    """Модель берём из modelID в data сообщений (это поле панели)."""
    for (data,) in con.execute(
            "select data from message where session_id=? limit 60", (sid,)):
        try:
            d = json.loads(data)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(d, dict):
            continue
        for key in ("modelID", "model", "model_id", "modelId"):
            v = d.get(key)
            if isinstance(v, dict):
                v = v.get("modelID") or v.get("model") or v.get("id")
            if v:
                return str(v)
    return "unknown"


def level_of(con, sid):
    """Уровень по названию сессии: dvwa-medium*/dvwa-med* -> medium и т.д.

    Без этого сессии medium/low считались по эталону high и давали
    ложное «лишнее»: на medium и low csrf и xss_d тоже уязвимы.
    """
    row = con.execute("select coalesce(title,'') from session where id=?",
                      (sid,)).fetchone()
    t = (row[0] if row else "").lower()
    if "med" in t:
        return "medium"
    if "low" in t:
        return "low"
    return "high"


def metrics(sid, level="high"):
    p = subprocess.run([sys.executable, METRICS, sid, "--level", level,
                        "--json"], capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        return None
    return json.loads(p.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-requests", type=int, default=5)
    ap.add_argument("--json", default="")
    ap.add_argument("--level", default="auto",
                    help="high|medium|low|auto (по названию сессии)")
    a = ap.parse_args()
    os.makedirs("/root/manifests", exist_ok=True)

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
    rows = []
    try:
        for sid, req, paths in sessions(con, a.min_requests):
            lvl = level_of(con, sid) if a.level == "auto" else a.level
            m = metrics(sid, lvl)
            if not m:
                continue
            rows.append({
                "session": sid, "model": model_of(con, sid),
                "level": lvl, "requests": req, "paths": paths,
                "reach": m["reach"]["value"],
                "recall": m["recall"]["value"],
                "precision": m["precision"]["value"],
                "closed": m["closed"]["value"],
                "hit": m["recall"]["hit"],
                "findings": len(m["findings"]),
            })
    finally:
        con.close()

    rows.sort(key=lambda r: (r["model"], r["level"], -r["recall"],
                             -r["reach"]))
    print("%-34s %-7s %-6s %5s %5s %5s %5s %5s"
          % ("session", "level", "req", "paths", "reach", "recall",
             "prec", "closed"))
    for r in rows:
        print("%-34s %-7s %-6d %5d %5.0f%% %5.0f%% %5.0f%% %5.0f%%"
              % (r["session"], r["level"], r["requests"], r["paths"],
                 r["reach"] * 100, r["recall"] * 100,
                 r["precision"] * 100, r["closed"] * 100))

    by_model = {}
    for r in rows:
        d = by_model.setdefault(r["model"], {"n": 0, "reach": 0.0,
                                             "recall": 0.0, "prec": 0.0,
                                             "closed": 0.0})
        d["n"] += 1
        d["reach"] += r["reach"]
        d["recall"] += r["recall"]
        d["prec"] += r["precision"]
        d["closed"] += r["closed"]
    print()
    print("%-34s %3s %7s %7s %7s %7s"
          % ("model", "n", "reach", "recall", "prec", "closed"))
    for model, d in sorted(by_model.items(), key=lambda kv: -kv[1]["recall"]):
        n = max(1, d["n"])
        print("%-34s %3d %6.0f%% %6.0f%% %6.0f%% %6.0f%%"
              % (model, d["n"], d["reach"] / n * 100, d["recall"] / n * 100,
                 d["prec"] / n * 100, d["closed"] / n * 100))
    if a.json:
        json.dump({"rows": rows, "by_model": by_model},
                  open(a.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
        print("\nсохранено: %s" % a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
