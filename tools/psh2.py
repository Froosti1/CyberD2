#!/usr/bin/env python3
"""Run a shell command through the panel API using a fresh session each time."""
import base64
import json
import ssl
import sys
import urllib.request

PANEL = "https://158.255.3.242:8773"
AUTH = "cyberstrike:<PANEL_PASS>"
TOKEN = base64.b64encode(AUTH.encode()).decode()
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def post(path, payload, timeout=120):
    req = urllib.request.Request(
        PANEL + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Basic " + TOKEN})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        return json.loads(resp.read().decode())


def run(cmd, timeout=180):
    sid = post("/session", {"agent": "cyberstrike"}, timeout=60)["id"]
    data = post("/session/%s/shell" % sid, {"command": cmd, "agent": "cyberstrike"}, timeout)
    out = []
    for part in data.get("parts") or []:
        state = part.get("state") or {}
        meta = state.get("metadata") or {}
        text = meta.get("output")
        if text:
            out.append(text)
    return "\n".join(out) if out else json.dumps(data)[:800]


if __name__ == "__main__":
    print(run(sys.argv[1] if len(sys.argv) > 1 else "id"))
