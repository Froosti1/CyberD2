#!/usr/bin/env python3
"""Wait for a panel report to finish, then download its PDF/HTML artefacts."""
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


def req_full(method, path, body=None, timeout=180):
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
        return e.code, dict(e.headers or {}), e.read()[:400]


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
    rid = sys.argv[1]
    minutes = float(sys.argv[2]) if len(sys.argv) > 2 else 15.0
    login()
    path = "/api/v1/reports/%s" % rid
    deadline = time.time() + minutes * 60
    data = {}
    while time.time() < deadline:
        st, _, raw = req_full("GET", path)
        try:
            data = json.loads(raw)
        except Exception:
            data = {"status": "unparsable", "raw": raw[:200].decode("utf-8", "replace")}
        status = (data.get("status") or "").lower()
        print("%s status=%s download=%s" % (time.strftime("%H:%M:%S"), status,
                                            data.get("download")), flush=True)
        if status in ("completed", "ready", "done", "failed", "error"):
            break
        time.sleep(15)

    urls = data.get("download") or []
    if isinstance(urls, str):
        urls = [urls]
    if not urls:
        print("NO_DOWNLOAD status=%s" % data.get("status"))
        return 1

    os.makedirs(OUTDIR, exist_ok=True)
    saved = []
    for u in urls:
        p = u.split("3443", 1)[-1] if u.startswith("http") else u
        st, hd, blob = req_full("GET", p)
        if st != 200 or not blob:
            print("download failed %s -> %s" % (u, st))
            continue
        ext = ".pdf" if ".pdf" in u.lower() else (".html" if ".html" in u.lower() else ".bin")
        out = os.path.join(OUTDIR, "acunetix-panel-report" + ext)
        with open(out, "wb") as fh:
            fh.write(blob)
        saved.append((out, len(blob), blob[:5]))
        print("saved %s bytes=%d header=%r" % (out, len(blob), blob[:5]))
    print("DONE saved=%d" % len(saved))
    return 0 if saved else 1


if __name__ == "__main__":
    sys.exit(main())
