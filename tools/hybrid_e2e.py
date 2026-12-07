#!/usr/bin/env python3
"""Hybrid check: the cloud model must delegate generation to the local model via MCP."""
import base64
import json
import ssl
import time
import urllib.parse
import urllib.request

PANEL = "https://127.0.0.1:8773"
AUTH = "Basic " + base64.b64encode(b"cyberstrike:<PANEL_PASS>").decode()
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
DIR = "/root/engagements/wondertech.ua"

PROMPT = ("Используй инструмент локальной модели (local_generate), чтобы она написала "
          "короткий Python-скрипт, печатающий строку LOCAL_BRIDGE_OK. Затем покажи результат "
          "и подтверди, что он получен от локальной модели. Больше ничего не запускай.")


def call(path, payload=None, method=None, timeout=300):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        PANEL + path, data=data, method=method or ("POST" if data else "GET"),
        headers={"Content-Type": "application/json", "Authorization": AUTH})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        body = resp.read().decode()
        return resp.status, (json.loads(body) if body.strip().startswith(("{", "[")) else body)


q = "?directory=" + urllib.parse.quote(DIR, safe="")
st, created = call("/session" + q, {"title": "hybrid-bridge-check", "agent": "cyberstrike"})
sid = created["id"]
print("session:", sid)

st, _ = call("/session/%s/prompt_async%s" % (sid, q), {
    "parts": [{"type": "text", "text": PROMPT}], "agent": "cyberstrike"})
print("prompt http:", st)

seen, tool_rows, final = set(), [], ""
for _ in range(70):
    time.sleep(5)
    try:
        st, data = call("/session/%s/message%s" % (sid, q), timeout=90)
    except Exception:
        continue
    msgs = data if isinstance(data, list) else (data.get("messages") or [])
    for m in msgs:
        for p in m.get("parts") or []:
            pid = p.get("id")
            if pid in seen:
                continue
            seen.add(pid)
            if p.get("type") == "tool":
                state = p.get("state") or {}
                out = str((state.get("metadata") or {}).get("output") or state.get("output") or "")
                tool_rows.append((p.get("tool"), state.get("status"), out[:160]))
            elif p.get("type") == "text" and p.get("text"):
                final = p["text"][:400]
    if any("local_generate" in str(t) and s == "completed" for t, s, _ in tool_rows) and final:
        break

for t, s, o in tool_rows:
    print("  tool=%s status=%s out=%r" % (t, s, o.replace("\n", " ")[:140]))
print("final:", final.replace("\n", " ")[:260])
ok = any("local_generate" in str(t) and s == "completed" for t, s, _ in tool_rows)
print("RESULT:", "PASS" if ok else "FAIL")
call("/session/" + sid, method="DELETE")
print("cleanup: done")
