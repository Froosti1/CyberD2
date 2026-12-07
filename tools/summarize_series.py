#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сводка по любой серии миссий: доля регистраций, интервал, повторы, очки.

Отличие от summarize_night.py: путь берётся аргументом, поэтому одна и та же
сводка работает для stage10, stage11 и следующих серий.

Запуск: python3 summarize_series.py /root/stage11_batch [--out report.md]
"""
import argparse
import json
import math
import os
import time

OUT_DEFAULT = "/root/SERIES-REPORT.md"


def wilson(k, n):
    if not n:
        return "—"
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return "%.0f–%.0f%%" % (max(0.0, c - h) * 100, min(1.0, c + h) * 100)


def read(path):
    rows = []
    if not os.path.exists(path):
        return rows
    for line in open(path, encoding="utf-8").read().splitlines()[1:]:
        p = line.split("\t")
        if len(p) < 7:
            continue
        rows.append({"tag": p[0], "sid": p[1], "score": p[2], "req": p[3],
                     "find": p[4], "report": p[5], "repeat": p[6],
                     "reason": p[7] if len(p) > 7 else ""})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--out", default=OUT_DEFAULT)
    a = ap.parse_args()

    rows = read(os.path.join(a.dir, "summary.tsv"))
    n = len(rows)
    reg = sum(1 for r in rows if r["find"] == "1")
    rep = sum(1 for r in rows if r["report"] == "1")
    ev = sum(1 for r in rows if r["req"] == "1")
    ok = sum(1 for r in rows if r["reason"].strip() == "OK")
    rep_vals = []
    scores = []
    for r in rows:
        try:
            rep_vals.append(int(r["repeat"]))
        except ValueError:
            pass
        try:
            scores.append(int(r["score"].replace("Итог:", "").strip()))
        except ValueError:
            pass
    zero = sum(1 for r in rows if r["reason"].strip().startswith("2:мало шагов"))

    L = []
    L.append("# Сводка серии %s" % os.path.basename(a.dir.rstrip("/")))
    L.append("")
    L.append("Сформировано %s UTC. Миссий: %d." % (
        time.strftime("%Y-%m-%d %H:%M"), n))
    L.append("")
    L.append("| tag | score | улики | находка | отчёт | repeat | reason |")
    L.append("|---|---|---|---|---|---|---|")
    for r in rows:
        L.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            r["tag"], r["score"], r["req"], r["find"], r["report"],
            r["repeat"], r["reason"]))
    L.append("")
    L.append("## Итоги")
    L.append("")
    L.append("- дошли до улик: **%d/%d**" % (ev, n))
    L.append("- **зарегистрировали находку: %d/%d (%.0f%%), 95%% интервал %s**"
             % (reg, n, 100.0 * reg / n if n else 0, wilson(reg, n)))
    L.append("- отчёт сформирован: %d/%d" % (rep, n))
    L.append("- чистота OK: %d/%d" % (ok, n))
    if rep_vals:
        L.append("- repeat_max: медиана %d, максимум %d"
                 % (sorted(rep_vals)[len(rep_vals) // 2], max(rep_vals)))
    if scores:
        L.append("- score: медиана %+d, среднее %+.1f, min %+d, max %+d"
                 % (sorted(scores)[len(scores) // 2],
                    sum(scores) / len(scores), min(scores), max(scores)))
    L.append("- срывов «0–1 шаг»: %d/%d" % (zero, n))

    md = "\n".join(L) + "\n"
    open(a.out, "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
