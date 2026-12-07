#!/usr/bin/env python3
"""Probe the user-provided HF datasets: features + first rows + total size."""
import json
import urllib.parse
import urllib.request

TOKEN = open("/root/.hf_token").read().strip()

DATASETS = [
    ("OpenIntelligenceNet/Offensive-Cybersecurity", "default", "train"),
    ("diondharmawan/precinct6-cybersecurity", "attack_reports", "train"),
    ("JaySuf/precinct6-cybersecurity", "attack_reports", "train"),
    ("Vyber07/cyber-security", "default", "test"),
    ("AarthShah/cybersecurity-dataset-v4", "default", "train"),
    ("AlicanKiraz0/Cybersecurity-Dataset-Fenrir-v2.1", "default", "train"),
    ("andersonbcdefg/red_teaming_reward_modeling_pairwise", "default", "train"),
    ("emgena/cybersec_jailbreak_redteaming_defense_teaser", "default", "train"),
    ("emgena/automated_redteaming_adversarial_jailbreak_eval_teaser", "default", "train"),
    ("antoniopelusi/redteaming", "default", "train"),
    ("Alibaba-AAIG/alibaba-ctf", "default", "test"),
    ("penfever/intercode-ctf-harbor", "default", "test"),
    ("penfever/gdm-in-house-ctf-harbor", "default", "test"),
    ("justinwangx/CTFtime", "default", "train"),
    ("0dAI/PentestingCommandLogic", "default", "train"),
    ("AlicanKiraz0/Cybersecurity-Dataset-v1", "default", "train"),
    ("trendmicro-ailab/Primus-Seed", "default", "train"),
    ("theelderemo/pentesting-explanations", "default", "train"),
    ("Canstralian/pentesting_dataset", "default", "train"),
    ("preemware/pentesting-eval", "default", "train"),
    ("cowWhySo/pentesting-dpo", "default", "train"),
]


def get(url):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def short(x, n=260):
    s = str(x)
    return s if len(s) <= n else s[:n] + "…"


for ds, config, split in DATASETS:
    print("=" * 78)
    print(f"{ds} [{config}/{split}]")
    try:
        url = ("https://datasets-server.huggingface.co/rows?dataset="
               + urllib.parse.quote(ds) + f"&config={urllib.parse.quote(config)}"
               + f"&split={split}&offset=0&length=3")
        data = get(url)
        features = [f["name"] for f in data.get("features", [])]
        rows = data.get("rows", [])
        print("  features:", features)
        print("  rows returned:", len(rows))
        for i, r in enumerate(rows[:2]):
            row = r.get("row", {})
            for k, v in row.items():
                print(f"    [{k}] {short(v)}")
        # total size
        try:
            info = get("https://datasets-server.huggingface.co/info?dataset="
                       + urllib.parse.quote(ds) + f"&config={urllib.parse.quote(config)}")
            splits = info.get("dataset_info", {}).get("splits", {}).get(split, {})
            print("  num_examples:", splits.get("num_examples"))
        except Exception as e2:
            print("  size lookup failed:", type(e2).__name__)
    except Exception as e:
        print("  ERROR:", type(e).__name__, short(e))
