#!/usr/bin/env python3
"""Discover the /api/v1/reports body shape from validation errors."""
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
TEMPLATE = "11111111-1111-1111-1111-111111111111"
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
                return r.status, raw
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:900].decode("utf-8", "replace")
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


def problems(resp):
    if not isinstance(resp, dict):
        return [("raw", str(resp)[:120])]
    out = []
    for block in resp.get("details") or []:
        for where in block.values():
            if isinstance(where, dict):
                for p in where.get("problems") or []:
                    out.append((p.get("param_path"), p.get("code"),
                                p.get("extra_property")))
    return out


def main():
    login()
    code, tpls = call("GET", "/api/v1/report_templates?l=3")
    if isinstance(tpls, dict):
        t = (tpls.get("templates") or [{}])[0]
        print("template keys:", sorted(t.keys()))
        print("accepted_sources:", json.dumps(t.get("accepted_sources"))[:500])
        print("sections:", json.dumps(t.get("sections"))[:300])

    code, scans = call("GET", "/api/v1/scans?l=6")
    rows = (scans.get("scans") if isinstance(scans, dict) else None) or []
    scan_id = sess_id = None
    for s in rows:
        cur = s.get("current_session") or {}
        if not scan_id:
            scan_id, sess_id = s.get("scan_id"), cur.get("scan_session_id")

    variants = [
        {"list_type": "scans"},
        {"list_type": "scans", "list_ids": [scan_id]},
        {"list_type": "scans", "ids": [scan_id]},
        {"list_type": "scans", "items": [scan_id]},
        {"list_type": "scans", "id": scan_id},
        {"list_type": "scans", "scan_ids": [scan_id]},
        {"list_type": "scans", "list": [scan_id]},
        {"list_type": "scans", "value": [scan_id]},
    ]
    for v in variants:
        body = {"template_id": TEMPLATE, "source": v}
        code, resp = call("POST", "/api/v1/reports", body)
        print("\n%s -> %s" % (json.dumps(v)[:90], code))
        for p in problems(resp)[:6]:
            print("   ", p)
        if code in (200, 201):
            print("   OK:", json.dumps(resp)[:300])
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
