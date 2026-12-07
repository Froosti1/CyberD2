#!/usr/bin/env python3
"""Start a panel-side scan now and watch whether the engine picks it up."""
import hashlib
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
TOKEN = [""]


def call(method, path, body=None, timeout=60, raw=False):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if TOKEN[0]:
        headers["X-Auth"] = TOKEN[0]
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            payload = r.read()
            return r.status, (payload if raw else (json.loads(payload) if payload else {}))
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:400].decode("utf-8", "replace")


def login():
    body = {"email": EMAIL,
            "password": hashlib.sha256(PW.encode()).hexdigest(),
            "remember_me": True, "logout_previous": True}
    data = json.dumps(body).encode()
    req = urllib.request.Request(BASE + "/api/v1/me/login", data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        TOKEN[0] = r.headers.get("X-Auth", "")
    print("login token:", len(TOKEN[0]))


def main():
    login()

    code, w = call("GET", "/api/v1/workers")
    print("\nworkers:", json.dumps(w)[:400] if isinstance(w, dict) else w)

    code, scans = call("GET", "/api/v1/scans?l=5")
    print("\nexisting scans:")
    for s in (scans.get("scans") or []):
        cur = s.get("current_session") if isinstance(s, dict) else None
        print("  %s target=%s session=%s" % (s.get("scan_id"), s.get("target_id"),
                                             json.dumps(cur)[:120] if cur else "none"))

    # create a fresh scan for the existing target
    code, tgt = call("GET", "/api/v1/targets?l=5")
    targets = tgt.get("targets") or []
    print("\ntargets:", [(t.get("target_id"), t.get("address")) for t in targets][:3])
    if not targets:
        print("no targets")
        return 1
    tid = targets[0]["target_id"]

    start = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    body = {"target_id": tid,
            "profile_id": "11111111-1111-1111-1111-111111111111",
            "schedule": {"disable": False, "start_date": start}}
    code, created = call("POST", "/api/v1/scans", body)
    print("\ncreate scan ->", code, json.dumps(created)[:300] if isinstance(created, dict) else created)

    sid = None
    if isinstance(created, dict):
        sid = created.get("scan_id")
    if not sid:
        code, scans = call("GET", "/api/v1/scans?l=1")
        rows = scans.get("scans") or []
        sid = rows[0]["scan_id"] if rows else None
    print("watching scan:", sid)

    for i in range(14):
        time.sleep(15)
        code, d = call("GET", "/api/v1/scans/%s" % sid)
        if not isinstance(d, dict):
            print("  poll %d -> %s %s" % (i, code, d))
            continue
        cur = d.get("current_session") or {}
        print("  t+%ds status=%s progress=%s session=%s" % (
            (i + 1) * 15, cur.get("status") or d.get("status"),
            cur.get("progress"), cur.get("scan_session_id")))
        if (cur.get("status") or "") in ("completed", "failed", "stopped"):
            break

    return 0


if __name__ == "__main__":
    sys.exit(main())
