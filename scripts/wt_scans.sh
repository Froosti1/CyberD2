#!/bin/bash
cd /root && timeout 120 python3 - <<'PY'
import sys
sys.path.insert(0, "/opt/axmcp")
import server

code, targets = server.ax_api("/api/v1/targets?l=10")
print("=== TARGETS ===")
for t in (targets.get("targets") or []):
    print("  %s  %s" % (t.get("target_id"), t.get("address")))

code, scans = server.ax_api("/api/v1/scans?l=8")
print()
print("=== SCANS ===")
for s in (scans.get("scans") or []):
    cur = s.get("current_session") or {}
    print("  %s | target=%s | %s | progress=%s | sess=%s" % (
        s.get("scan_id"), (s.get("target_id") or "")[:8],
        cur.get("status") or s.get("status"), cur.get("progress"),
        (cur.get("scan_session_id") or "")[:8]))

print()
print("=== WONDERTECH VULNS ===")
code, v = server.ax_api("/api/v1/vulnerabilities?l=30")
vulns = v.get("vulnerabilities") or []
for x in vulns:
    url = x.get("affects_url") or ""
    if "wondertech" in url.lower():
        print("  %s sev=%s cvss=%s %s | %s" % (
            (x.get("vuln_id") or "")[:10], x.get("severity"), x.get("cvss_score"),
            (x.get("vt_name") or "")[:40], url[:60]))
print("total vulns on instance:", len(vulns))
PY

echo
echo "=== wvsc running: $(pgrep -c wvsc) ==="
ps -eo etimes,cmd 2>/dev/null | grep '[w]vsc /scan' | head -2 | cut -c1-140
