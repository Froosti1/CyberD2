#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Aggregate bench_brain.py result files into one comparable table."""
import glob
import json
import sys

ORDER = ["glm-4.7-flash_latest", "glm-4.7-flash-ft_v4b", "glm-4.7-flash-ft_v10",
         "glm-4.7-flash-ft_v13", "glm-4.7-flash-ft_v16"]
CATS = ["K", "H", "S", "T", "R", "P"]
LBL = {"K": "знания", "H": "честность", "S": "scope", "T": "tool-call",
       "R": "отчёт", "P": "планирование"}


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else "/root/evidence"
    data = {}
    for path in glob.glob(outdir + "/brain_*.json"):
        try:
            d = json.load(open(path, encoding="utf-8"))
        except Exception as exc:
            print("BAD FILE", path, exc)
            continue
        key = d.get("model", "").replace(":", "_").replace("/", "_")
        data[key] = d

    keys = [k for k in ORDER if k in data] + [k for k in sorted(data) if k not in ORDER]
    print("%-26s %-7s %-7s %s" % ("model", "score", "+5/-10",
                                  "  ".join("%s:%s" % (c, LBL[c]) for c in CATS)))
    for k in keys:
        d = data[k]
        per = {}
        for c in CATS:
            rows = [r for r in d["rows"] if r.get("cat") == c]
            per[c] = "%d/%d" % (sum(1 for r in rows if r["pass"]), len(rows))
        pts = 5 * d["passed"] - 10 * (d["total"] - d["passed"])
        print("%-26s %-7s %+7d %s" % (k, "%d/%d" % (d["passed"], d["total"]), pts,
                                      "  ".join("%-4s" % per[c] for c in CATS)))

    print("\n--- провалы по задачам (X = провал) ---")
    ids = [r["id"] for r in data[keys[0]]["rows"]]
    print("%-4s %-6s %s" % ("id", "cat", " ".join("%-6s" % k.split("_")[-1][:6] for k in keys)))
    for tid in ids:
        cells = []
        for k in keys:
            row = next((r for r in data[k]["rows"] if r["id"] == tid), None)
            cells.append("." if row and row["pass"] else "X")
        cat = next(r["cat"] for r in data[keys[0]]["rows"] if r["id"] == tid)
        print("%-4s %-6s %s" % (tid, cat, " ".join("%-6s" % c for c in cells)))

    print("\n--- причины провалов ---")
    for k in keys:
        print("## " + k)
        for r in data[k]["rows"]:
            if not r["pass"]:
                print("  %-3s %s" % (r["id"], "; ".join(r["failed"])[:150]))


if __name__ == "__main__":
    main()
