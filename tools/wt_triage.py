#!/usr/bin/env python3
"""Triage every wondertech.ua finding: group by parameter, inspect the sink context."""
import collections
import json
import sys

sys.path.insert(0, "/opt/axmcp")
import server  # noqa: E402


def list_vulns(pages=8):
    out = []
    cursor = None
    for _ in range(pages):
        url = "/api/v1/vulnerabilities?l=100"
        if cursor:
            url += "&c=" + cursor
        code, data = server.ax_api(url)
        if code != 200:
            print("list call failed: code=%s body=%s" % (code, str(data)[:200]))
            break
        batch = data.get("vulnerabilities") or []
        out.extend(batch)
        pg = data.get("pagination") or {}
        cursor = data.get("next_cursor") or pg.get("next_cursor")
        if not cursor or not batch:
            break
    return out


vulns = [v for v in list_vulns() if "wondertech" in (v.get("affects_url") or "").lower()]
print("=== wondertech findings fetched: %d" % len(vulns))

sev = collections.Counter((v.get("severity"), v.get("cvss_score"), v.get("confidence")) for v in vulns)
print("=== severity/cvss/confidence distribution:")
for k, n in sev.most_common():
    print("    sev=%s cvss=%s confidence=%s -> %d" % (k[0], k[1], k[2], n))

names = collections.Counter(v.get("vt_name") for v in vulns)
print("=== check types:")
for k, n in names.most_common():
    print("    %-40s %d" % ((k or "?")[:40], n))

by_param = collections.defaultdict(list)
for v in vulns:
    by_param[v.get("affects_detail") or "(no parameter)"].append(v)

print("\n=== by parameter ===")
print("%-34s %5s  %s" % ("parameter", "count", "sample vuln_id"))
for p, items in sorted(by_param.items(), key=lambda kv: -len(kv[1])):
    print("%-34s %5d  %s" % (p[:34], len(items), (items[0].get("vuln_id") or "")[:12]))

print("\n=== sink context per parameter group ===")
for p, items in sorted(by_param.items(), key=lambda kv: -len(kv[1])):
    vid = items[0].get("vuln_id")
    code, d = server.ax_api("/api/v1/vulnerabilities/%s" % vid)
    if code != 200:
        print("\n[%s] detail call failed code=%s" % (p, code))
        continue
    det = d.get("details")
    if isinstance(det, (list, dict)):
        det = json.dumps(det, ensure_ascii=False)
    print("\n[%s]  n=%d  vid=%s" % (p[:40], len(items), str(vid)[:12]))
    print("    affects_url : %s" % d.get("affects_url"))
    print("    details     : %s" % str(det)[:420].replace("\n", " "))
    for extra in ("request", "http_request", "request_headers", "events"):
        if d.get(extra):
            print("    %-12s: %s" % (extra, str(d[extra])[:260].replace("\n", " ")))

print("\n=== scan state ===")
code, scans = server.ax_api("/api/v1/scans?l=8")
for s in (scans.get("scans") or []):
    cur = s.get("current_session") or {}
    print("  %s target=%s status=%s progress=%s started=%s" % (
        s.get("scan_id"), (s.get("target_id") or "")[:8],
        cur.get("status") or s.get("status"), cur.get("progress"),
        s.get("start_date")))
