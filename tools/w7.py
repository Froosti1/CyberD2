#!/usr/bin/env python3
"""Try to generate a PDF report: inspect the template, then probe body shapes."""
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
        return e.code, e.read()[:500].decode("utf-8", "replace")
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
    code, tpl = call("GET", "/api/v1/report_templates/" + TEMPLATE)
    print("template ->", code)
    print(json.dumps(tpl, indent=1)[:2200] if isinstance(tpl, (dict, list)) else tpl)

    code, scans = call("GET", "/api/v1/scans?l=6")
    rows = (scans.get("scans") if isinstance(scans, dict) else None) or []
    scan_id = None
    sess_id = None
    for s in rows:
        cur = s.get("current_session") or {}
        if not scan_id:
            scan_id = s.get("scan_id")
            sess_id = cur.get("scan_session_id")
    print("\nusing scan=%s session=%s" % (scan_id, sess_id))

    stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    candidates = [
        ("scans/list", {"template_id": TEMPLATE,
                        "source": {"list_type": "scans", "list_id": [scan_id]}}),
        ("scan_result/list", {"template_id": TEMPLATE,
                              "source": {"list_type": "scan_result", "list_id": [sess_id]}}),
        ("sources/scans", {"template_id": TEMPLATE, "sources": {"scans": [scan_id]}}),
        ("flat source", {"template_id": TEMPLATE, "source": {"scans": [scan_id]}}),
        ("generation_date", {"template_id": TEMPLATE,
                             "source": {"list_type": "scans", "list_id": [scan_id]},
                             "generation_date": stamp}),
        ("no source", {"template_id": TEMPLATE}),
    ]
    for name, body in candidates:
        code, resp = call("POST", "/api/v1/reports", body)
        text = json.dumps(resp)[:260] if isinstance(resp, (dict, list)) else str(resp)[:260]
        print("\n[%s] -> %s %s" % (name, code, text))
        if code in (200, 201):
            rid = resp.get("report_id") if isinstance(resp, dict) else None
            print("  report_id:", rid)
            for _ in range(6):
                time.sleep(4)
                c2, d2 = call("GET", "/api/v1/reports/%s" % rid)
                st = d2.get("status") if isinstance(d2, dict) else d2
                print("   poll:", c2, json.dumps(d2)[:200] if isinstance(d2, dict) else d2)
                if isinstance(d2, dict) and (d2.get("status") or "").lower() in ("completed", "ready", "failed"):
                    break
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
