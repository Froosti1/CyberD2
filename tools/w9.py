#!/usr/bin/env python3
"""Generate a PDF report for the newest scan and download it.

Confirmed body shape from the panel UI bundle:
    {"template_id": <uuid>, "source": {"list_type": "scans", "id_list": [<scan uuid>]}}
POST returns 201 + Location; the report object exposes a "download" list of URLs.
"""
import hashlib
import http.cookiejar
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

BASE = "https://127.0.0.1:3443"
EMAIL = "admin@cyberstrike.local"
PW = "Ax!2024Cs"
TEMPLATE = "11111111-1111-1111-1111-111111111111"
OUTDIR = "/root/engagements/testaspnet.vulnweb.com/acunetix"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
JAR = http.cookiejar.CookieJar()
OPENER = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(JAR),
    urllib.request.HTTPSHandler(context=CTX),
)
TOKEN = [""]


def req_full(method, path, body=None, timeout=120):
    """Return (status, headers, body_bytes)."""
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Accept": "application/json"}
    if data:
        headers["Content-Type"] = "application/json"
    if TOKEN[0]:
        headers["X-Auth"] = TOKEN[0]
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()[:600]


def call(method, path, body=None, timeout=120):
    st, hd, raw = req_full(method, path, body, timeout)
    try:
        return st, hd, json.loads(raw)
    except Exception:
        return st, hd, raw.decode("utf-8", "replace")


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


def pick_source():
    st, _, scans = call("GET", "/api/v1/scans?l=8")
    rows = (scans.get("scans") if isinstance(scans, dict) else None) or []
    best = None
    for s in rows:
        cur = s.get("current_session") or {}
        cand = ("scan_result", cur.get("scan_session_id")) if cur.get("scan_session_id") else None
        if cand and not best:
            best = cand
    scan = rows[0]["scan_id"] if rows else None
    return scan, (rows[0].get("current_session") or {}).get("scan_session_id")


def main():
    login()
    scan_id, sess_id = pick_source()
    print("scan=%s session=%s" % (scan_id, sess_id))
    if not scan_id:
        print("no scans to report on")
        return 1

    attempts = [("scans", [scan_id])]
    if sess_id:
        attempts.append(("scan_result", [sess_id]))
        attempts.append(("scans", [scan_id, sess_id]))

    rid = loc = None
    for list_type, ids in attempts:
        body = {"template_id": TEMPLATE, "source": {"list_type": list_type, "id_list": ids}}
        st, hd, resp = call("POST", "/api/v1/reports", body)
        print("[%s %s] -> %s %s" % (list_type, len(ids), st, json.dumps(resp)[:220]))
        if st in (200, 201):
            loc = hd.get("Location") or hd.get("location")
            rid = (resp.get("report_id") if isinstance(resp, dict) else None)
            print("  Location:", loc, "report_id:", rid)
            break

    if not loc and not rid:
        print("report generation was rejected")
        return 1

    path = loc if loc else "/api/v1/reports/%s" % rid
    if path.startswith("http"):
        path = path.split("3443", 1)[-1]
    data = {}
    for i in range(20):
        st, _, data = call("GET", path)
        status = (data.get("status") if isinstance(data, dict) else None) or ""
        print("  poll %d: %s status=%s" % (i, st, status))
        if status.lower() in ("completed", "ready", "done", "failed", "error"):
            break
        time.sleep(5)

    print("report object:", json.dumps(data)[:600] if isinstance(data, dict) else data)
    downloads = (data.get("download") if isinstance(data, dict) else None) or []
    print("downloads:", downloads)
    pdf_url = None
    for u in downloads:
        if ".pdf" in u.lower():
            pdf_url = u
    if not pdf_url:
        print("no pdf in download list")
        return 1

    if pdf_url.startswith("http"):
        pdf_path = pdf_url.split("3443", 1)[-1]
    else:
        pdf_path = pdf_url
    st, hd, blob = req_full("GET", pdf_path, timeout=180)
    os.makedirs(OUTDIR, exist_ok=True)
    out = os.path.join(OUTDIR, "acunetix-panel-report.pdf")
    with open(out, "wb") as fh:
        fh.write(blob)
    print("saved %s bytes=%d header=%r" % (out, len(blob), blob[:5]))
    if blob[:4] != b"%PDF":
        print("NOT_A_PDF")
        return 2
    print("PDF_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
