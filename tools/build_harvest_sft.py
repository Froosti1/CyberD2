#!/usr/bin/env python3
"""Round-27 corpus builder (prepared now, used at the >=200 threshold).

Reads the harvest quarantine (/root/datasets/harvest/harvest-*.jsonl) and
assembles sft27 corpus: trajectory records (kind='trajectory') in the same
format as the historical corpora (sft22-sft26). No training happens here —
output only, for inspection and the future train_round run.
"""
import json
import sys
from pathlib import Path

HARVEST = Path("/root/datasets/harvest")
OUT_DIR = Path("/root/datasets/sft27")


def main():
    records = []
    for f in sorted(HARVEST.glob("harvest-*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            # validate the trajectory shape expected by the training pipeline
            msgs = rec.get("messages")
            if not isinstance(msgs, list) or not msgs:
                continue
            has_tools = any(isinstance(m, dict) and m.get("tool_calls")
                            for m in msgs)
            if not has_tools:
                continue
            records.append(rec)

    print("records from harvest:", len(records))
    if len(records) < 200:
        print("POROG NE DOSTIGNUT:", len(records), "/ 200 — раунд 27 не запускается")
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "train.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("sft27 train.jsonl written:", len(records), "records ->", out)


if __name__ == "__main__":
    main()
