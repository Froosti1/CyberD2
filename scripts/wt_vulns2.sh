#!/bin/bash
cd /root && timeout 150 python3 - <<'PY'
import sys, collections
sys.path.insert(0, "/opt/axmcp")
import server

code, data = server.ax_api("/api/v1/vulnerabilities?l=100")
vulns = [v for v in (data.get("vulnerabilities") or [])
         if "wondertech" in (v.get("affects_url") or "").lower()]
print("wondertech findings:", len(vulns), "(of", len(data.get("vulnerabilities") or []), "returned)")

groups = collections.Counter()
for v in vulns:
    groups[(v.get("vt_name") or "?", v.get("affects_detail") or "-")] += 1

print()
print("%-40s %-26s %s" % ("check", "parameter", "count"))
for (name, param), n in groups.most_common(25):
    print("%-40s %-26s %d" % (name[:40], str(param)[:26], n))

# severity breakdown
sev = collections.Counter(str(v.get("severity")) for v in vulns)
print()
print("severity:", dict(sev))

print()
print("=== XSS FINDING DETAIL (first one) ===")
for v in vulns:
    if "scripting" in (v.get("vt_name") or "").lower():
        vid = v.get("vuln_id")
        code2, d = server.ax_api("/api/v1/vulnerabilities/%s" % vid)
        for k in ("vuln_id", "vt_name", "affects_url", "affects_detail", "severity",
                  "cvss_score", "confidence", "status", "last_seen"):
            print("  %-14s %s" % (k, d.get(k)))
        for k in ("details", "evidence", "request", "output"):
            if d.get(k):
                print("  %-14s %s" % (k, str(d[k])[:800].replace("\n", " ")))
        break
PY
