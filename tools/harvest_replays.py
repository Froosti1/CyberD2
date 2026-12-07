#!/usr/bin/env python3
"""Harvest clean trajectories from verified-good sessions -> round-26 corpus (sft27).

Sources:
  1) fresh platform-fixed acceptance sessions (XSS 8/8, IDOR 7/8 from
     accept_v26shim.log);
  2) good_sessions.json (curated, points >= 55).
Extraction uses the SAME clean criteria as b32.build_trajectory.
"""
import json
import os
import sqlite3
import sys
from collections import Counter

sys.path.insert(0, "/root")
import build_corpus_v32 as b32  # noqa: E402

SRC = "/root/datasets/sft24"
OUT = "/root/datasets/sft27"
DB = b32.DB

FRESH_GOOD = [
    "ses_df6680b85ffeNJODxqG15OLrfL",  # XSS 8/8 (v26-shim, 23.11)
    "ses_df66adfbdffe7wlhwEATMRy2Ei",  # IDOR 7/8 (v26-shim, 23.11)
]


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    replay = b32.load_replay()
    schemas = b32.tool_schemas(replay)
    print("schemas from replay:", len(schemas))

    candidates = list(FRESH_GOOD)
    try:
        gs = json.load(open("/root/evidence/good_sessions.json", encoding="utf-8"))
        candidates += [s["session"] for s in gs.get("sessions", [])]
    except OSError:
        pass

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    harvested, seen, errors = [], set(), 0
    for sid in candidates:
        if sid in seen:
            continue
        seen.add(sid)
        if len(harvested) >= 40:
            break
        try:
            rec = b32.build_trajectory(con, sid, schemas)
        except Exception as exc:  # noqa: BLE001
            errors += 1
            print("  error", sid, type(exc).__name__)
            continue
        if rec:
            harvested.append(rec)
            print("  +", sid, "| steps:", len(rec["messages"]) // 2 - 1)
        else:
            print("  -", sid, "(не чистая)")
    con.close()
    print("harvested:", len(harvested), "errors:", errors)

    train = load_jsonl(f"{SRC}/train.jsonl") + harvested
    val = load_jsonl(f"{SRC}/val.jsonl") + harvested[:6]
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/train.jsonl", "w", encoding="utf-8") as fh:
        for r in train:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(f"{OUT}/val.jsonl", "w", encoding="utf-8") as fh:
        for r in val:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(f"{OUT}/stats.json", "w", encoding="utf-8") as fh:
        json.dump({"train": dict(Counter(r["kind"] for r in train)),
                   "val": dict(Counter(r["kind"] for r in val))}, fh, indent=1)
    print("train:", len(train), Counter(r["kind"] for r in train))
    print("val:", len(val), Counter(r["kind"] for r in val))
    print("written to", OUT)


if __name__ == "__main__":
    main()
