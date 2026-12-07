#!/usr/bin/env python3
"""Full Acunetix chain for one target, with a single login.

Usage:  python3 ax_chain_run.py <target-url> [host-label]
Steps:  login -> find/create target -> start scan -> poll -> export findings.
Everything is logged to stdout; the scan runs inside this process, so keep it
in the background and tail the log.

Acunetix specifics handled here:
  * password is sha256(password) hex
  * one active session only -> logout_previous=True on login
  * token comes back in the X-Auth response header
  * the session is bound to the ui_session cookie -> one requests.Session
"""
import hashlib
import json
import os
import sys
import time

import requests
from requests.packages.urllib3.exceptions import InsecureRequestWarning

requests.packages.urllib3.disable_warnings(InsecureRequestWarning)

ENV = "/root/.ax.env"


def load_env():
    cfg = {}
    if os.path.exists(ENV):
        for line in open(ENV, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                cfg[key.strip()] = val.strip()
    return cfg


class Client:
    def __init__(self, cfg):
        self.base = cfg["AX_URL"].rstrip("/")
        self.email = cfg.get("AX_USER", "")
        self.password = cfg.get("AX_PASS", "")
        self.s = requests.Session()
        self.s.verify = False
        self.token = ""

    def login(self):
        body = {
            "email": self.email,
            "password": hashlib.sha256(self.password.encode()).hexdigest(),
            "remember_me": True,
            "logout_previous": True,
        }
        r = self.s.post(self.base + "/api/v1/me/login", json=body, timeout=60)
        tok = r.headers.get("X-Auth", "")
        if r.status_code not in (200, 204) or not tok:
            raise SystemExit("login failed: %s %s" % (r.status_code, r.text[:200]))
        self.token = tok
        print("[+] login ok, token %d chars" % len(tok), flush=True)

    def call(self, method, path, **kw):
        headers = {"X-Auth": self.token, "Accept": "application/json",
                   "Content-Type": "application/json"}
        return self.s.request(method, self.base + path, headers=headers, timeout=kw.pop("timeout", 90), **kw)

    def targets(self):
        r = self.call("GET", "/api/v1/targets")
        r.raise_for_status()
        return r.json().get("targets") or []

    def add_target(self, url):
        r = self.call("POST", "/api/v1/targets",
                      json={"address": url, "description": "CyberStrike scan", "criticality": "10"})
        if r.status_code not in (200, 201):
            raise SystemExit("add target failed: %s %s" % (r.status_code, r.text[:300]))
        return r.json().get("target_id")

    def profiles(self):
        r = self.call("GET", "/api/v1/scanning_profiles")
        r.raise_for_status()
        return r.json().get("scanning_profiles") or []

    def start_scan(self, target_id, profile_id):
        """Acunetix 13.x: POST /api/v1/scans requires target_id + profile_id + schedule."""
        body = {
            "target_id": target_id,
            "profile_id": profile_id,
            "schedule": {"disable": False,
                         "start_date": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())},
        }
        r = self.call("POST", "/api/v1/scans", json=body)
        if r.status_code not in (200, 201):
            raise SystemExit("start scan failed: %s %s" % (r.status_code, r.text[:300]))
        data = r.json()
        scan_id = data.get("scan_id") or (data.get("scan") or {}).get("scan_id")
        if not scan_id:
            scan_id = self.latest_scan_id()
        return scan_id

    def latest_scan_id(self):
        r = self.call("GET", "/api/v1/scans?l=5")
        if not r.ok:
            return ""
        rows = r.json().get("scans") or []
        return (rows[0].get("scan_id") if rows else "") or ""

    def scan_status(self, scan_id):
        r = self.call("GET", "/api/v1/scans/%s" % scan_id)
        if not r.ok:
            return "unknown", None
        data = r.json()
        session = data.get("current_session") or {}
        return session.get("status") or data.get("status") or "unknown", session

    def vulns(self, scan_id):
        r = self.call("GET", "/api/v1/vulnerabilities?scan_id=%s&l=500" % scan_id)
        if not r.ok:
            raise SystemExit("vulns failed: %s %s" % (r.status_code, r.text[:300]))
        return r.json().get("vulnerabilities") or []


SEV = {"0": "info", "1": "low", "2": "medium", "3": "high", "4": "critical"}


def main():
    if len(sys.argv) < 2:
        print("usage: ax_chain_run.py <target-url> [host-label]")
        return 2
    url = sys.argv[1]
    host = sys.argv[2] if len(sys.argv) > 2 else url.split("//")[-1].split("/")[0]
    cfg = load_env()
    if not cfg.get("AX_URL"):
        print("no AX_URL in /root/.ax.env")
        return 2

    c = Client(cfg)
    c.login()

    target_id = ""
    for t in c.targets():
        if (t.get("address") or "").rstrip("/") == url.rstrip("/"):
            target_id = t.get("target_id")
            print("[+] reusing target %s" % target_id, flush=True)
            break
    if not target_id:
        target_id = c.add_target(url)
        print("[+] created target %s" % target_id, flush=True)

    profiles_list = c.profiles()
    profile_id = "11111111-1111-1111-1111-111111111111"
    for p in profiles_list:
        if (p.get("name") or "").lower() == "full scan":
            profile_id = p.get("profile_id") or profile_id
            break
    print("[+] profile %s (%s)" % (profile_id, len(profiles_list)), flush=True)

    scan_id = c.start_scan(target_id, profile_id)
    if not scan_id:
        raise SystemExit("scan created but scan_id could not be determined")
    print("[+] scan started %s" % scan_id, flush=True)

    outdir = os.path.join("/root/engagements", host, "acunetix")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "scan-id.txt"), "w") as fh:
        fh.write("%s\ntarget=%s\n" % (scan_id, target_id))

    deadline = time.time() + 4 * 3600
    last = None
    while time.time() < deadline:
        status, session = c.scan_status(scan_id)
        if (status, (session or {}).get("threat")) != last:
            print("[*] status=%s threat=%s" % (status, (session or {}).get("threat")), flush=True)
            last = (status, (session or {}).get("threat"))
        if status in ("completed", "failed", "stopped", "aborted"):
            break
        time.sleep(30)

    findings = c.vulns(scan_id)
    json_path = os.path.join(outdir, "findings.json")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(findings, fh, indent=2, ensure_ascii=False)

    md_path = os.path.join(outdir, "findings.md")
    counts = {}
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("# Acunetix findings for %s\n\nscan: %s\n\n" % (host, scan_id))
        fh.write("| severity | name | url | parameter |\n|---|---|---|---|\n")
        for v in findings:
            sev = SEV.get(str(v.get("severity")), "?")
            name = (v.get("vt_name") or (v.get("vt_info") or {}).get("name") or "?")
            url_v = v.get("affects_url") or "?"
            detail = v.get("affects_detail") or ""
            counts[sev] = counts.get(sev, 0) + 1
            fh.write("| %s | %s | %s | %s |\n" % (sev, name.replace("|", "/"),
                                                  url_v.replace("|", "/"), str(detail).replace("|", "/")[:100]))

    print("[+] findings=%d %s" % (len(findings), json.dumps(counts)), flush=True)
    print("[+] json=%s\n[+] md=%s" % (json_path, md_path), flush=True)
    for v in findings[:40]:
        print("    [%s] %s -- %s" % (SEV.get(str(v.get("severity")), "?"),
                                     (v.get("vt_name") or "?")[:60], (v.get("affects_url") or "?")[:80]),
              flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
