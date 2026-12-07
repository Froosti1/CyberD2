#!/usr/bin/env python3
"""Report panel scan state and any findings the engine imported."""
import hashlib
import http.cookiejar
import json
import ssl
import sys
import urllib.error
import urllib.request

BASE = "https://127.0.0.1:3443"
EMAIL = "admin@cyberstrike.local"
PW = "Ax!2024Cs"

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
JAR = http.cookiejar.CookieJar()
OPENER = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(JAR),
    urllib.request.HTTPSHandler(context=CTX),
)
TOKEN = [""]


def call(method, path, body=None, timeout=90):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if TOKEN[0]:
        headers["X-Auth"] = TOKEN[0]
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=timeout) as r:
            payload = r.read()
            return r.status, (json.loads(payload) if payload else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300].decode("utf-8", "replace")
    except Exception as e:
        return 0, repr(e)


def login():
    body = {"email": EMAIL,
            "password": hashlib.sha256(PW.encode()).hexdigest(),
            "remember_me": True, "logout_previous": True}
    req = urllib.request.Request(BASE + "/api/v1/me/login",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    with OPENER.open(req, timeout=60) as r:
        TOKEN[0] = r.headers.get("X-Auth", "")


def main():
    login()
    code, scans = call("GET", "/api/v1/scans?l=6")
    rows = (scans.get("scans") if isinstance(scans, dict) else None) or []
    print("scans -> %s (%d)" % (code, len(rows)))
    for s in rows:
        cur = s.get("current_session") or {}
        print("  %s | %s | %s | progress=%s | sess=%s" % (
            s.get("scan_id"), s.get("target_id", "")[:8],
            cur.get("status") or s.get("status"), cur.get("progress"),
            (cur.get("scan_session_id") or "")[:8]))

    for path in ("/api/v1/vulnerabilities?l=20",
                 "/api/v1/vulnerabilities?l=5&status=open"):
        code, v = call("GET", path)
        if not isinstance(v, dict):
            print("%s -> %s %s" % (path, code, v))
            continue
        vulns = v.get("vulnerabilities") or []
        print("%s -> %s total=%s shown=%d" % (path, code, v.get("pagination", {}).get("total") if isinstance(v.get("pagination"), dict) else v.get("total"), len(vulns)))
        for x in vulns[:12]:
            print("   %s sev=%.1f %s | %s | sess=%s" % (
                x.get("vuln_id", "")[:8], x.get("severity") or 0,
                (x.get("vt_name") or "")[:44], (x.get("affects_url") or "")[:52],
                (x.get("scan_session_id") or "")[:8]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
