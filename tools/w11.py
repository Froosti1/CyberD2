#!/usr/bin/env python3
"""Inspect a few vulnerabilities: session binding, timestamps, severity fields."""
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
    headers = {"Accept": "application/json"}
    if data:
        headers["Content-Type"] = "application/json"
    if TOKEN[0]:
        headers["X-Auth"] = TOKEN[0]
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=timeout) as r:
            raw = r.read()
            try:
                return r.status, json.loads(raw)
            except Exception:
                return r.status, raw[:300].decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300].decode("utf-8", "replace")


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
    code, lst = call("GET", "/api/v1/vulnerabilities?l=3")
    vulns = (lst.get("vulnerabilities") if isinstance(lst, dict) else None) or []
    print("list ->", code, "count:", len(vulns))
    for v in vulns:
        vid = v.get("vuln_id")
        print("\n--", vid, v.get("vt_name"), v.get("severity"), v.get("severity_label"))
        print("   keys:", sorted(v.keys())[:22])
        code2, d = call("GET", "/api/v1/vulnerabilities/%s" % vid)
        if isinstance(d, dict):
            for k in ("vuln_id", "scan_session_id", "scan_id", "target_id", "status",
                      "first_seen", "last_seen", "severity", "severity_label", "cvss_score"):
                if k in d:
                    print("   %s = %s" % (k, d[k]))
    code, v = call("GET", "/api/v1/vulnerabilities?l=1&c=severity_level")
    print("\nfilters sample:", json.dumps(v)[:200] if not isinstance(v, str) else v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
