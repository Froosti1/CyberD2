#!/usr/bin/env python3
"""Print the full POST /api/v1/scans response so the MCP tool can parse it."""
import hashlib
import http.cookiejar
import json
import ssl
import sys
import time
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
            return r.status, dict(r.headers), json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()[:400].decode("utf-8", "replace")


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
    code, _, targets = call("GET", "/api/v1/targets?l=5")
    tid = (targets.get("targets") or [{}])[0].get("target_id")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    body = {"target_id": tid,
            "profile_id": "11111111-1111-1111-1111-111111111111",
            "schedule": {"disable": False, "start_date": stamp}}
    code, hd, resp = call("POST", "/api/v1/scans", body)
    print("status:", code)
    print("headers:", {k: v for k, v in hd.items() if k.lower() in ("location", "content-type")})
    print("body:", json.dumps(resp, indent=1)[:1200] if isinstance(resp, dict) else resp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
