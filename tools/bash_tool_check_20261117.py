#!/usr/bin/env python3
"""Create a session, run one bash command through the agent's shell tool, then delete it."""
import base64
import json
import ssl
import urllib.request

PANEL = "https://127.0.0.1:8773"
AUTH = "Basic " + base64.b64encode(b"cyberstrike:<PANEL_PASS>").decode()
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def call(path, payload=None, method=None, timeout=120):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(PANEL + path, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Content-Type": "application/json", "Authorization": AUTH})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        body = resp.read().decode()
        return resp.status, (json.loads(body) if body.strip().startswith(("{", "[")) else body)


status, created = call("/session?directory=/root/engagements/wondertech.ua", {"title": "bash-tool-check"})
sid = created["id"]
print("session:", sid, "http", status)

status, res = call("/session/%s/shell?directory=/root/engagements/wondertech.ua" % sid,
                   {"command": "echo BASH_OK; pwd; ls /root/engagements/wondertech.ua | head -3",
                    "agent": "cyberstrike"})
texts = []
for part in res.get("parts") or []:
    state = part.get("state") or {}
    if state.get("status") == "error":
        texts.append("ERROR: " + str(state.get("error"))[:300])
    out = state.get("output") or {}
    for item in (out.get("items") or []):
        if item.get("type") == "stdout":
            texts.append(item.get("text", "").rstrip())
print("shell_result:", " | ".join(texts)[:500] or json.dumps(res)[:400])

status, _ = call("/session/" + sid, method="DELETE")
print("cleanup_delete:", status)
