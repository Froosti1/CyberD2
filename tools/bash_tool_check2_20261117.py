#!/usr/bin/env python3
"""Run bash through the agent shell tool, print raw result, always delete the session."""
import base64
import json
import ssl
import urllib.request

PANEL = "https://127.0.0.1:8773"
AUTH = "Basic " + base64.b64encode(b"cyberstrike:<PANEL_PASS>").decode()
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def call(path, payload=None, method=None, timeout=150):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(PANEL + path, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Content-Type": "application/json", "Authorization": AUTH})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        body = resp.read().decode()
        try:
            return resp.status, json.loads(body)
        except Exception:
            return resp.status, body


sid = None
try:
    status, created = call("/session?directory=/root/engagements/wondertech.ua", {"title": "bash-tool-check"})
    sid = created["id"]
    print("session:", sid, "http", status)

    status, res = call("/session/%s/shell?directory=/root/engagements/wondertech.ua" % sid,
                       {"command": "echo BASH_OK; pwd; ls /root/engagements/wondertech.ua | head -3",
                        "agent": "cyberstrike"})
    print("http:", status)
    print(json.dumps(res, ensure_ascii=False)[:1200])
finally:
    if sid:
        try:
            st, _ = call("/session/" + sid, method="DELETE")
            print("cleanup_delete:", st)
        except Exception as exc:
            print("cleanup_failed:", str(exc)[:120])
