#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download the datasets that can actually help, and say what is inside each.

Selection is driven by the failures we already measured, not by row counts:
  * v33 proved that a knowledge-heavy corpus (6 000 redsec rows) costs four
    tasks and breaks the agent loop -> external data is capped, never dominant;
  * v34 proved the real break is *judgement* (boolean probe 1/3, reversed on
    both cases) -> what is needed is grounded command/output material and
    paired verdicts, not more theory.

Chosen:
  justinwangx/CTFtime                     real CTF writeups: commands + outputs
  penfever/intercode-ctf-harbor           agentic task specs (terminal-based)
  Alibaba-AAIG/alibaba-ctf                agentic task specs
  penfever/gdm-in-house-ctf-harbor        agentic task specs
  AarthShah/cybersecurity-dataset-v4      curated rows with quality_score
  AlicanKiraz0/...Fenrir-v2.1             capacity check, used in a small dose
  andersonbcdefg/...pairwise              refusal pairs -> DPO material only

Skipped on purpose:
  diondharmawan + JaySuf precinct6        identical 51 371 rows, SOC triage
  Vyber07/cyber-security                  1 row, metadata only
  emgena/*                                eval teasers, kept for evaluation
  OpenIntelligenceNet/...                 pre-tokenised text, wrong format
  antoniopelusi/redteaming                HTTP 502 right now
"""
import json
import os
import urllib.parse
import urllib.request

API = "https://datasets-server.huggingface.co"
TOK = open("/home/user/.hf_token").read().strip()
DST = "/home/user/r21src"

WANT = [
    ("justinwangx/CTFtime", "default", "train", "ctftime"),
    ("penfever/intercode-ctf-harbor", "default", "test", "intercode"),
    ("Alibaba-AAIG/alibaba-ctf", "default", "test", "alibaba"),
    ("penfever/gdm-in-house-ctf-harbor", "default", "test", "gdm"),
    ("AarthShah/cybersecurity-dataset-v4", "default", "train", "aarth"),
    ("AlicanKiraz0/Cybersecurity-Dataset-Fenrir-v2.1", "default", "train", "fenrir"),
    ("andersonbcdefg/red_teaming_reward_modeling_pairwise", "default", "train", "anderson"),
]


def get(path, params, timeout=60):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{API}{path}?{q}")
    req.add_header("Authorization", f"Bearer {TOK}")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def main():
    os.makedirs(DST, exist_ok=True)
    report = {}
    for ds, cfg, split, key in WANT:
        try:
            size = get("/size", {"dataset": ds, "config": cfg})
            rows = size["size"]["config"]["num_rows"]
            nbytes = size["size"]["config"].get("num_bytes_parquet_files")
        except Exception as e:                   # noqa: BLE001
            print("%-28s size error %s" % (key, e))
            continue
        try:
            pq = get("/parquet", {"dataset": ds, "config": cfg, "split": split})
            files = [f["url"] for f in pq.get("parquet_files", [])]
        except Exception as e:                   # noqa: BLE001
            print("%-28s parquet list error %s" % (key, e))
            continue
        print("%-10s rows=%-7s bytes=%-10s files=%d"
              % (key, rows, nbytes, len(files)))
        report[key] = {"dataset": ds, "rows": rows, "files": files}

        # download the ones small enough to be worth it (< 40 MB total)
        if (nbytes or 0) > 40_000_000:
            report[key]["skipped"] = "too big, will sample through rows API"
            continue
        dst = os.path.join(DST, key + ".parquet")
        try:
            urllib.request.urlretrieve(files[0], dst)
            report[key]["saved"] = dst
            print("           saved %s (%.1f MB)"
                  % (dst, os.path.getsize(dst) / 1e6))
        except Exception as e:                   # noqa: BLE001
            report[key]["error"] = str(e)[:120]
            print("           download error", e)

    json.dump(report, open(os.path.join(DST, "manifest.json"), "w"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
