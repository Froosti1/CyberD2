#!/usr/bin/env python3
"""Run a shell command on the VPS through the CyberStrike panel shell API."""
import base64
import json
import ssl
import sys
import urllib.request

PANEL = "https://158.255.3.242:8773"
AUTH = "cyberstrike:Kx9#pQ2!vLm7$Rt4"
SID = "ses_e1cdc499fffe0b6owhskZdfz0p"

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

TOKEN = base64.b64encode(AUTH.encode()).decode()


def run(cmd, timeout=300):
    body = json.dumps({"command": cmd, "agent": "cyberstrike"}).encode()
    req = urllib.request.Request(
        "%s/session/%s/shell" % (PANEL, SID),
        data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + TOKEN},
    )
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        data = json.loads(resp.read().decode())
    parts = data.get("parts") or []
    for part in parts:
        state = part.get("state") or {}
        meta = state.get("metadata") or {}
        out = meta.get("output") or state.get("output")
        if out is not None:
            return out
    return json.dumps(data)[:2000]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "id"
    print(run(cmd))
