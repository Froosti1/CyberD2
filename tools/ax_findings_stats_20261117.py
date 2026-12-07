#!/usr/bin/env python3
"""Summarize the imported mission findings."""
import collections
import json

PATH = "/root/engagements/wondertech.ua/acunetix/findings-7209c16a-794b-4f25-8f5f-4f189127252a.json"
rows = json.load(open(PATH, encoding="utf-8"))
print("total:", len(rows))
print("severity:", dict(collections.Counter(r.get("severity") for r in rows)))
print("names:", dict(collections.Counter(r.get("vt_name") for r in rows)))
print("unique_urls:", len({r.get("affects_url") for r in rows}))
print("unique_params:", len({(r.get("affects_url"), r.get("affects_detail")) for r in rows}))
for (url, detail), count in collections.Counter(
        (r.get("affects_url"), r.get("affects_detail")) for r in rows).most_common(8):
    print("  x%d %s | %s" % (count, url, detail))
