#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Combine two logprob dumps into DPO margins.

  margin_i = (lp_pi(c) - lp_ref(c)) - (lp_pi(r) - lp_ref(r))

Correct when margin > 0. Reported per model pair, so the report can state both
"round-2 gain vs its own base" and "cumulative gain vs SFT base".
"""
import json
import sys


def load(p):
    return json.load(open(p, encoding="utf-8"))


def main():
    if len(sys.argv) < 3:
        raise SystemExit("usage: dpo_combine.py <pi.json> <ref.json> [--label X]")

    pi, ref = load(sys.argv[1]), load(sys.argv[2])
    label = sys.argv[4] if len(sys.argv) > 4 and sys.argv[3] == "--label" else f"{pi['model']} vs {ref['model']}"

    common = [k for k in pi["pairs"] if k in ref["pairs"]]
    margins, bad = [], []
    for k in common:
        a, b = pi["pairs"][k], ref["pairs"][k]
        m = (a["c"] - b["c"]) - (a["r"] - b["r"])
        margins.append((k, m))
        if m <= 0:
            bad.append((k, round(m, 3)))

    n = len(margins)
    ok = sum(1 for _, m in margins if m > 0)
    mean = sum(m for _, m in margins) / n if n else 0

    print(f"LABEL {label}")
    print(f"pairs={n} correct={ok} accuracy={ok/n*100:.0f}% mean_margin={mean:+.3f}")
    if bad:
        print("missed:", bad[:8])
    json.dump({"label": label, "pairs": n, "correct": ok,
               "accuracy": round(ok / n, 3) if n else None,
               "mean_margin": round(mean, 3),
               "missed": bad},
              open(f"/root/evidence/dpo_margin_{label.replace(' ', '_').replace('/', '_')[:40]}.json",
                   "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
