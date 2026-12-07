#!/usr/bin/env python3
"""End-to-end: a panel session driven by DeepSeek must call bash and return its output."""
import base64
import json
import ssl
import sys
import time
import urllib.parse
import urllib.request

PANEL = "https://127.0.0.1:8773"
AUTH = "Basic " + base64.b64encode(b"cyberstrike:<PANEL_PASS>").decode()
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
DIR = "/root/engagements/wondertech.ua"
MODEL = sys.argv[1] if len(sys.argv) > 1 else "deepseek-chat"

PROMPT = ("Run the shell command `echo DS_E2E_OK; hostname` with the bash tool, "
          "then report its exact output. Do not run any other command.")


def call(path, payload=None, method=None, timeout=240):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        PANEL + path, data=data, method=method or ("POST" if data else "GET"),
        headers={"Content-Type": "application/json", "Authorization": AUTH})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        body = resp.read().decode()
        return resp.status, (json.loads(body) if body.strip().startswith(("{", "[")) else body)


q = "?directory=" + urllib.parse.quote(DIR, safe="")
status, created = call("/session" + q, {"title": "ds-e2e-check", "agent": "cyberstrike"})
sid = created["id"]
print("session:", sid, "http", status)

t0 = time.time()
status, _ = call("/session/%s/prompt_async%s" % (sid, q), {
    "model": {"providerID": "deepseek", "modelID": MODEL},
    "agent": "cyberstrike",
    "parts": [{"type": "text", "text": PROMPT}],
})
print("prompt http:", status)

seen = set()
tools, final_text, tokens = [], "", None
for _ in range(60):
    time.sleep(5)
    try:
        st, data = call("/session/%s/message%s" % (sid, q), timeout=90)
    except Exception as exc:
        print("poll error:", str(exc)[:120])
        continue
    msgs = data if isinstance(data, list) else (data.get("messages") or [])
    if not msgs:
        st, data = call("/session/%s" % sid, timeout=90)
        msgs = data.get("messages") or []
    for m in msgs:
        info = m.get("info") or {}
        if info.get("tokens") and info["tokens"].get("input"):
            tokens = info["tokens"]
        for p in m.get("parts") or []:
            pid = p.get("id")
            if pid in seen:
                continue
            seen.add(pid)
            if p.get("type") == "tool" and p.get("tool") == "bash":
                state = p.get("state") or {}
                out = (state.get("metadata") or {}).get("output") or state.get("output") or ""
                tools.append((state.get("status"),
                              (state.get("input") or {}).get("command"),
                              str(out)[:120]))
            elif p.get("type") == "text" and p.get("text"):
                final_text = p["text"][:400]
    if tools and any(s == "completed" for s, _, _ in tools) and final_text:
        break

elapsed = time.time() - t0
print("elapsed: %.1fs" % elapsed)
for s, cmd, out in tools:
    print("  tool=%s cmd=%r out=%r" % (s, (cmd or "")[:60], out))
print("tokens:", tokens)
print("final:", final_text.replace("\n", " ")[:300])

ok = any("DS_E2E_OK" in out for _, _, out in tools)
print("RESULT:", "PASS" if ok else "FAIL")

call("/session/" + sid, method="DELETE")
print("cleanup: done")
