#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сводка по серии прогонов: recall, свои команды/отчёты, медиана."""
import json
import statistics
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "/root/series_medium2.jsonl"
rows = [json.loads(l) for l in open(PATH, encoding="utf-8") if l.strip()]
for r in rows:
    print("%-4s recall=%.3f own_bash=%2d own_reports=%d rows=%2d missed=%2d"
          % (r["tag"], r["recall"], r["own_bash"], r["own_reports"],
             r["rows"], len(r["missed"])))
rec = [r["recall"] for r in rows]
print("n=%d median=%.3f mean=%.3f min=%.3f max=%.3f"
      % (len(rec), statistics.median(rec), sum(rec) / len(rec), min(rec), max(rec)))
print("полные (recall>=0.923):", [r["tag"] for r in rows if r["recall"] >= 0.9])
print("сломанные (<0.5):", [r["tag"] for r in rows if r["recall"] < 0.5])
