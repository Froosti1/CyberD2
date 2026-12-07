#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dvwa_merge.py — склеивает пресканы: base + добор по модулям.

    dvwa_merge.py <base.json> <patch.json> <out.json>
"""
import json
import sys


def key(f):
    return (f.get("endpoint") or "").rstrip("/")


def main():
    base = json.load(open(sys.argv[1], encoding="utf-8"))
    patch = json.load(open(sys.argv[2], encoding="utf-8"))

    index = {key(f): f for f in base.get("findings", [])}
    for f in patch.get("findings", []):
        ev = f.get("evidence") or {}
        if not ev.get("request_id"):
            continue
        index[key(f)] = f
    base["findings"] = list(index.values())

    reg = []
    for f in base["findings"]:
        ev = f.get("evidence") or {}
        if not ev.get("request_id"):
            continue
        reg.append({
            "title": f["title"], "description": f["description"],
            "severity": f["severity"], "cvss_score": f["cvss"],
            "cwe_id": f["cwe"], "endpoint": f["endpoint"],
            "poc": "Запрос %s %s; улика %s" % (ev.get("method"), ev.get("url"),
                                               ev["request_id"]),
            "evidence_request_ids": [ev["request_id"]],
            "steps_to_reproduce": f["steps"],
        })
    base["registration"] = reg
    json.dump(base, open(sys.argv[3], "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("находок: %d, с уликой: %d" % (len(base["findings"]), len(reg)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
