#!/usr/bin/env python3
"""Start a panel-side scan now and watch whether the engine picks it up.

Acunetix binds an API session to BOTH the ui_session cookie and the X-Auth
token, so every request goes through one opener with a shared cookie jar.
"""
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
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if TOKEN[0]:
        headers["X-Auth"] = TOKEN[0]
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with OPENER.open(req, timeout=timeout) as r:
            payload = r.read()
            return r.status, (json.loads(payload) if payload else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:400].decode("utf-8", "replace")
    except Exception as e:
        return 0, repr(e)


def login():
    body = {"email": EMAIL,
            "password": hashlib.sha256(PW.encode()).hexdigest(),
            "remember_me": True, "logout_previous": True}
    data = json.dumps(body).encode()
    req = urllib.request.Request(BASE + "/api/v1/me/login", data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with OPENER.open(req, timeout=60) as r:
        TOKEN[0] = r.headers.get("X-Auth", "")
    print("login token: %d chars, cookies: %s" % (
        len(TOKEN[0]), [c.name for c in JAR]))


def main():
    login()

    code, w = call("GET", "/api/v1/workers")
    if isinstance(w, dict):
        ws = w.get("workers") or []
        print("workers: %d" % len(ws))
        for x in ws:
            print("  %s app=%s status=%s endpoint=%s" % (
                x.get("worker_id"), x.get("scanning_app"),
                x.get("status"), x.get("endpoint")))
    else:
        print("workers ->", code, w)

    code, scans = call("GET", "/api/v1/scans?l=5")
    print("scans ->", code)
    rows = (scans.get("scans") if isinstance(scans, dict) else None) or []
    for s in rows:
        cur = s.get("current_session") or {}
        print("  %s session=%s status=%s" % (s.get("scan_id"),
                                             cur.get("scan_session_id"), cur.get("status")))

    code, tgt = call("GET", "/api/v1/targets?l=5")
    targets = (tgt.get("targets") if isinstance(tgt, dict) else None) or []
    print("targets:", [(t.get("target_id"), t.get("address")) for t in targets][:3])
    if not targets:
        return 1
    tid = targets[0]["target_id"]

    start = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    body = {"target_id": tid,
            "profile_id": "11111111-1111-1111-1111-111111111111",
            "schedule": {"disable": False, "start_date": start}}
    code, created = call("POST", "/api/v1/scans", body)
    print("create scan ->", code, json.dumps(created)[:250] if isinstance(created, dict) else created)

    sid = created.get("scan_id") if isinstance(created, dict) else None
    if not sid:
        code, latest = call("GET", "/api/v1/scans?l=1")
        rows = (latest.get("scans") if isinstance(latest, dict) else None) or []
        sid = rows[0]["scan_id"] if rows else None
    print("watching:", sid)

    for i in range(12):
        time.sleep(15)
        code, d = call("GET", "/api/v1/scans/%s" % sid)
        if not isinstance(d, dict):
            print("  t+%ds poll -> %s" % ((i + 1) * 15, code))
            continue
        cur = d.get("current_session") or {}
        print("  t+%ds status=%s progress=%s sess=%s" % (
            (i + 1) * 15, cur.get("status") or d.get("status"),
            cur.get("progress"), cur.get("scan_session_id")))
        if (cur.get("status") or "") in ("completed", "failed", "stopped"):
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
