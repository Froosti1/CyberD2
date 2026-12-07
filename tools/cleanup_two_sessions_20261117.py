#!/usr/bin/env python3
"""Delete the four one-shot shell sessions left over from API probing."""
import base64
import json
import ssl
import urllib.request

PANEL = "https://127.0.0.1:8773"
AUTH = "Basic " + base64.b64encode(b"cyberstrike:<PANEL_PASS>").decode()
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

IDS = [
    "ses_e16f868ffffemrsRl3jfUn4IAy",
    "ses_e16f86a60ffeywnpHihW8ZH4eL",
    "ses_e16f8801fffePBycI4LQGGjrm8",
    "ses_e173036a5ffeyJ7VBLxaJjU5jl",
]

for sid in IDS:
    req = urllib.request.Request(PANEL + "/session/" + sid, method="DELETE",
                                 headers={"Authorization": AUTH})
    try:
        with urllib.request.urlopen(req, timeout=60, context=CTX) as resp:
            print("deleted", sid, resp.status)
    except Exception as exc:
        print("failed", sid, str(exc)[:120])

req = urllib.request.Request(PANEL + "/session", headers={"Authorization": AUTH})
with urllib.request.urlopen(req, timeout=60, context=CTX) as resp:
    data = json.loads(resp.read().decode())
print("sessions_now:", len(data if isinstance(data, list) else data.get("sessions", [])))
