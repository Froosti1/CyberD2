#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сводка батча этапа 6: 8 миссий XSS на пропатченном шиме.

Читает /root/stage6_batch/summary.tsv, считает:
  * сколько сессий дали reason=OK (это и есть «схарвестed»);
  * распределение причин отказа;
  * медиану и среднее по score;
  * наличие REQ / FND / REPORT и repeat_max;
  * сравнение с базой до патчей (1–2 из 9).
"""
import json
import os
import statistics
import sys

PATH = "/root/stage6_batch/summary.tsv"


def num(tok):
    if tok is None:
        return None
    tok = str(tok).strip()
    if not tok:
        return None
    try:
        return int(tok)
    except ValueError:
        return None


def score_delta(tok):
    tok = (tok or "").strip()
    if not tok:
        return None
    if tok.startswith("Итог:"):
        tok = tok.split(":", 1)[1]
    tok = tok.replace("+", "")
    return num(tok)


def main():
    if not os.path.exists(PATH):
        raise SystemExit("нет %s" % PATH)
    rows = []
    with open(PATH, encoding="utf-8") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip():
                continue
            parts = line.split("\t")
            parts += [""] * (len(header) - len(parts))
            rows.append(dict(zip(header, parts)))

    if not rows:
        raise SystemExit("summary.tsv пуст")

    reasons = {}
    for r in rows:
        reasons[r["reason"]] = reasons.get(r["reason"], 0) + 1
    ok = reasons.get("OK", 0)
    scores = [score_delta(r.get("score")) for r in rows]
    scores = [s for s in scores if s is not None]
    reps = [num(r.get("repeat_max")) for r in rows]
    reps = [x for x in reps if x is not None]

    print("сессий: %d" % len(rows))
    print("reason=OK: %d/%d (%.0f%%)" % (ok, len(rows), 100.0 * ok / len(rows)))
    print("причины: %s" % json.dumps(reasons, ensure_ascii=False, sort_keys=True))
    if scores:
        print("score: median %+d, mean %+.1f, min %+d, max %+d"
              % (statistics.median(scores), sum(scores) / len(scores),
                 min(scores), max(scores)))
    if reps:
        print("repeat_max: median %d, max %d, значений >5: %d"
              % (statistics.median(reps), max(reps), sum(1 for x in reps if x > 5)))
    for col in ("req", "find", "report"):
        vals = [num(r.get(col)) or 0 for r in rows]
        print("%s=1: %d/%d" % (col.upper(), sum(1 for v in vals if v), len(rows)))

    print("\nпо миссиям:")
    print("  tag    score  req fnd rep  rep_max  reason")
    for r in rows:
        print("  %-6s %-6s %-3s %-3s %-3s %-8s %s"
              % (r.get("tag", "?"), r.get("score", "?"), r.get("req", "?"),
                 r.get("find", "?"), r.get("report", "?"),
                 r.get("repeat_max", "?"), r.get("reason", "?")))

    print("\nбаза до патчей: 1–2 OK из 9 серий; критерий этапа 6: ≥6/8 и повторов <20%")


if __name__ == "__main__":
    sys.exit(main())
