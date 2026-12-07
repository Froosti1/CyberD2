#!/usr/bin/env python3
import json
import time
import urllib.parse
import urllib.request

TOKEN = open("/root/.hf_token").read().strip()

RETRY = [
    ("0dAI/PentestingCommandLogic", "default", "train"),
    ("AlicanKiraz0/Cybersecurity-Dataset-v1", "default", "train"),
    ("theelderemo/pentesting-explanations", "default", "train"),
]


def get(url):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())


def short(x, n=300):
    s = str(x)
    return s if len(s) <= n else s[:n] + "…"


for ds, config, split in RETRY:
    print("=" * 78)
    print(f"{ds} [{config}/{split}]")
    ok = False
    for attempt in range(3):
        try:
            url = ("https://datasets-server.huggingface.co/rows?dataset="
                   + urllib.parse.quote(ds) + f"&config={urllib.parse.quote(config)}"
                   + f"&split={split}&offset=0&length=3")
            data = get(url)
            ok = True
            break
        except Exception as e:
            print(f"  attempt {attempt+1} failed: {type(e).__name__} {short(e)}")
            time.sleep(20)
    if not ok:
        continue
    features = [f["name"] for f in data.get("features", [])]
    rows = data.get("rows", [])
    print("  features:", features, "| rows:", len(rows))
    for r in rows[:2]:
        for k, v in r.get("row", {}).items():
            print(f"    [{k}] {short(v)}")
    try:
        info = get("https://datasets-server.huggingface.co/info?dataset="
                   + urllib.parse.quote(ds) + f"&config={urllib.parse.quote(config)}")
        print("  num_examples:", info.get("dataset_info", {}).get("splits", {}).get(split, {}).get("num_examples"))
    except Exception as e:
        print("  size lookup failed:", type(e).__name__)
