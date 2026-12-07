#!/usr/bin/env python3
"""Inspect the pagination metadata of the vulnerabilities endpoint."""
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

code, data = ax.ax_api("/api/v1/vulnerabilities?l=5")
print("http", code, "top_keys:", list(data.keys()))
for key, value in data.items():
    if key != "vulnerabilities":
        print(key, "=", json.dumps(value)[:400])
ids = [row.get("vuln_id") for row in data.get("vulnerabilities") or []]
print("page1 ids:", ids)

code, data2 = ax.ax_api("/api/v1/vulnerabilities?l=5&p=2")
ids2 = [row.get("vuln_id") for row in data2.get("vulnerabilities") or []]
print("page2 ids:", ids2, "| new:", len(set(ids2) - set(ids)))

for param in ("c=", "cursor=", "page=", "offset="):
    try:
        code, d = ax.ax_api("/api/v1/vulnerabilities?l=5&" + param + "5")
        got = [r.get("vuln_id") for r in d.get("vulnerabilities") or []]
        print(param, "-> new:", len(set(got) - set(ids)))
    except Exception as exc:
        print(param, "->", str(exc)[:90])
