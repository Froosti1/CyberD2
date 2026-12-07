#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Round-20 corpus (v34): the champion corpus plus the two contracts no model had.

Why this shape
--------------
v26 (352 replay + 19 trajectories + 14 rules = 385 records) is still the best
model on the clean bench: 16/20. v32 added nothing but data and lost one task;
v33 added 6000 redsec records and lost four. So the variable this round is not
volume but *content*: 28 new rules that answer the two tasks every model failed
(C-T1 evidence contract, C-K4 blind SSRF) and the loop that came back in the
v33 acceptance run (identical command repeated 30 times).

No external knowledge layer here on purpose:
  * Primus-Instruct / Primus-Seed are gated=auto; the account token returns
    194-byte "restricted" stubs until the operator clicks Agree, and the
    community mirrors carry only README files.
  * the redsec layer was measured on v33: -4 tasks. Adding it back would
    confound the one variable this round is testing.
The CWE identifiers inside the new rules (CWE-79/89/639/918) come from the CWE
1000.csv that is already on the box, and the OOB numbers come from the live lab
runs recorded in rules_r20.py.

Output: /root/datasets/sft21 (train/val/stats).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, "/root")
import build_corpus_v32 as b          # noqa: E402
import rules_r20                       # noqa: E402

DST = "/root/datasets/sft21"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-traj", type=int, default=120)
    a = ap.parse_args()

    replay = b.load_replay()
    traj = b.load_trajectories(replay, a.max_traj)
    old_rules = b.load_rules()
    new_rules = rules_r20.ROWS
    print("replay=%d traj=%d old_rules=%d new_rules=%d"
          % (len(replay), len(traj), len(old_rules), len(new_rules)))

    rows = replay + traj + old_rules + new_rules
    stats = b.write_split(rows, os.path.basename(DST))

    # fail loudly if any new rule lost its closing answer during cleaning
    bad = [r for r in new_rules
           if not str(r["messages"][-1].get("content") or "").strip()]
    if bad:
        raise SystemExit("empty final answer in %d new rules" % len(bad))
    json.dump(stats, open(os.path.join(DST, "stats.json"), "w"),
              ensure_ascii=False, indent=1)
    print("готово:", DST)


if __name__ == "__main__":
    main()
