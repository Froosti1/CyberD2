#!/usr/bin/env python3
"""Dump the API schema for /api/v1/reports and existing report jobs."""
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


def raw(method, path, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Accept": "application/json"}
    if data:
        headers["Content-Type"] = "application/json"
    if TOKEN[0]:
        headers["X-Auth"] = TOKEN[0]
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, repr(e).encode()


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
    spec = None
    for path in ("/api/v1/swagger.json", "/swagger.json", "/api/v1/openapi.json"):
        code, body = raw("GET", path)
        print("%s -> %s (%d bytes)" % (path, code, len(body)))
        if code == 200 and body[:1] == b"{":
            spec = json.loads(body)
            break
    if spec:
        with open("/root/acunetix-openapi.json", "wb") as fh:
            fh.write(json.dumps(spec).encode())
        paths = spec.get("paths") or {}
        for p in sorted(paths):
            if "report" in p:
                print("PATH", p, sorted((paths[p] or {}).keys()))
        reps = paths.get("/api/v1/reports") or {}
        post = reps.get("post") or {}
        print("\nPOST /api/v1/reports params:")
        print(json.dumps(post.get("parameters") or post.get("requestBody") or {}, indent=1)[:1800])
        comps = (spec.get("components") or {}).get("schemas") or spec.get("definitions") or {}
        for name in comps:
            if "report" in name.lower():
                print("\nSCHEMA", name)
                print(json.dumps(comps[name], indent=1)[:1500])

    code, body = raw("GET", "/api/v1/reports")
    print("\nGET /api/v1/reports -> %s %s" % (code, body[:600].decode("utf-8", "replace")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
