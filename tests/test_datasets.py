#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch-test every dataset endpoint the operator supplied.

For each dataset: resolve the real config/split, get the row count, get the
field list, and pull two sample rows. Prints one compact line per dataset so
"works / doesn't work" is decided by response, not by hope.

Concurrency is bounded (6 threads) because the datasets-server rate-limits
aggressively: an earlier bulk probe returned HTTP 502 on a parallel burst.
"""
import concurrent.futures as cf
import json
import urllib.parse
import urllib.request

API = "https://datasets-server.huggingface.co"
TOK = open("/home/user/.hf_token").read().strip()

SPECS = [
    ("OpenIntelligenceNet/Offensive-Cybersecurity", None, None, False),
    ("diondharmawan/precinct6-cybersecurity", "attack_reports", "train", False),
    ("JaySuf/precinct6-cybersecurity", "attack_reports", "train", False),
    ("Vyber07/cyber-security", None, None, True),
    ("AarthShah/cybersecurity-dataset-v4", None, None, False),
    ("AlicanKiraz0/Cybersecurity-Dataset-Fenrir-v2.1", None, None, False),
    ("andersonbcdefg/red_teaming_reward_modeling_pairwise", None, None, False),
    ("emgena/cybersec_jailbreak_redteaming_defense_teaser", None, None, False),
    ("emgena/automated_redteaming_adversarial_jailbreak_eval_teaser", None, None, False),
    ("antoniopelusi/redteaming", None, None, False),
    ("Alibaba-AAIG/alibaba-ctf", None, None, False),
    ("penfever/intercode-ctf-harbor", None, None, False),
    ("penfever/gdm-in-house-ctf-harbor", None, None, False),
    ("justinwangx/CTFtime", None, None, False),
]


def get(path, params, auth, timeout=45):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{API}{path}?{q}")
    if auth:
        req.add_header("Authorization", f"Bearer {TOK}")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def probe(spec):
    ds, cfg, split, auth = spec
    out = {"ds": ds, "auth": auth, "http": None, "rows": None,
           "cfg": cfg, "split": split, "fields": [], "sample": "", "err": ""}
    try:
        s = get("/splits", {"dataset": ds}, auth)
        pairs = [(x["config"], x["split"]) for x in s.get("splits", [])]
        out["all_cfg"] = sorted({c for c, _ in pairs})
        if not pairs:
            out["err"] = "нет splits"
            return out
        if cfg and (cfg, split or "train") in pairs:
            c, sp = cfg, split or "train"
        elif cfg and any(c == cfg for c, _ in pairs):
            c = cfg
            sp = next(x for cc, x in pairs if cc == cfg)
        else:
            c, sp = pairs[0]
        out["cfg"], out["split"] = c, sp

        size = get("/size", {"dataset": ds, "config": c}, auth)
        out["rows"] = size.get("size", {}).get("config", {}).get("num_rows")

        rows = get("/rows", {"dataset": ds, "config": c, "split": sp,
                             "offset": 0, "length": 2}, auth)
        out["fields"] = [f["name"] for f in rows.get("features", [])]
        rs = rows.get("rows", [])
        if rs:
            r0 = rs[0]["row"]
            parts = []
            for k, v in list(r0.items())[:3]:
                sv = str(v).replace("\n", " ")
                parts.append(f"{k}={sv[:90]}")
            out["sample"] = " | ".join(parts)
        out["http"] = 200
    except urllib.error.HTTPError as e:
        out["http"] = e.code
        try:
            out["err"] = json.loads(e.read().decode())["error"][:100]
        except Exception:
            out["err"] = str(e.reason)[:100]
    except Exception as e:                       # noqa: BLE001
        out["err"] = f"{type(e).__name__}: {e}"[:120]
    return out


def main():
    results = []
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for r in ex.map(probe, SPECS):
            results.append(r)

    ok = [r for r in results if r["http"] == 200]
    print("ВСЕГО: %d | РАБОТАЮТ: %d | НЕ РАБОТАЮТ: %d"
          % (len(results), len(ok), len(results) - len(ok)))
    print()
    print("%-52s %-5s %-9s %-34s %s"
          % ("датасет", "http", "строк", "config/split", "поля"))
    print("-" * 150)
    for r in results:
        name = r["ds"] if len(r["ds"]) <= 50 else r["ds"][:47] + "..."
        cfg = f'{r["cfg"]}/{r["split"]}' if r["cfg"] else "-"
        flds = ",".join(r["fields"][:6]) if r["fields"] else (r["err"] or "?")
        print("%-52s %-5s %-9s %-34s %s"
              % (name, r["http"], r["rows"], cfg, flds[:60]))
    print()
    print("=== образцы ===")
    for r in ok:
        print("##", r["ds"])
        print("   ", r["sample"][:300])
    bad = [r for r in results if r["http"] != 200]
    if bad:
        print("\n=== ошибки ===")
        for r in bad:
            print("  %-50s %s  %s" % (r["ds"][:50], r["http"], r["err"]))

    json.dump(results, open("/home/user/evidence22/datasets_test.json", "w"),
              ensure_ascii=False, indent=1)
    print("\n-> /home/user/evidence22/datasets_test.json")


if __name__ == "__main__":
    main()
