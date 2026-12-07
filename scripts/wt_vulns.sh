#!/bin/bash
DB=/root/.local/share/cyberstrike/cyberstrike.db
S=ses_e1a2fc110ffeWery2yH4MUX17x

echo "=== 1. MISSION last 6 substantive texts ==="
sqlite3 "$DB" "select substr(replace(json_extract(data,'\$.text'),char(10),' '),1,240) from part where session_id='$S' and json_extract(data,'\$.type')='text' and length(json_extract(data,'\$.text'))>80 order by time_created desc limit 6;"

echo
echo "=== 2. MISSION activity ==="
sqlite3 "$DB" "select datetime(max(time_created)/1000,'unixepoch','localtime') from part where session_id='$S';"
date '+now:  %Y-%m-%d %H:%M:%S'
echo "runner: $(systemctl is-active mission-wt)"

echo
echo "=== 3. VULN DETAIL: unique vt_name + parameter ==="
cd /root && timeout 120 python3 - <<'PY'
import sys, json, collections
sys.path.insert(0, "/opt/axmcp")
import server
code, data = server.ax_api("/api/v1/vulnerabilities?l=200")
vulns = [v for v in (data.get("vulnerabilities") or [])
         if "wondertech" in (v.get("affects_url") or "").lower()]
print("wondertech findings:", len(vulns))
groups = collections.Counter()
for v in vulns:
    groups[(v.get("vt_name"), v.get("affects_detail") or "-")] += 1
print()
print("%-42s %-24s %s" % ("check", "parameter", "count"))
for (name, param), n in groups.most_common(20):
    print("%-42s %-24s %d" % ((name or "?")[:42], str(param)[:24], n))

print()
print("=== ONE XSS FINDING, full detail ===")
for v in vulns:
    if v.get("vt_name") == "Cross site scripting":
        vid = v.get("vuln_id")
        code2, d = server.ax_api("/api/v1/vulnerabilities/%s" % vid)
        for k in ("vuln_id", "vt_name", "affects_url", "affects_detail", "severity",
                  "cvss_score", "confidence", "status", "last_seen"):
            print("  %-14s %s" % (k, d.get(k)))
        ev = d.get("details") or d.get("evidence") or ""
        print("  evidence     : %s" % str(ev)[:700])
        break
PY
