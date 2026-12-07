#!/usr/bin/env python3
"""Verify the hybrid setup: DeepSeek provider through the panel, plus the local small model."""
import json
import subprocess
import time
import urllib.error
import urllib.request

KEY = open("/root/.ds.key").read().strip()
PANEL = "http://127.0.0.1:4096"


def get(url, timeout=30, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode()


def post(url, payload, timeout=90, headers=None):
    h = {"Content-Type": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=h, method="POST")
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode(), time.time() - t
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()[:300], time.time() - t


print("=== /etc/hosts overrides")
hosts = open("/etc/hosts").read()
print([ln for ln in hosts.splitlines() if "deepseek" in ln.lower()] or "none")

print("=== upstream /v1/models")
try:
    st, body = get("https://api.deepseek.com/v1/models", headers={"Authorization": "Bearer " + KEY})
    print("http", st, [m.get("id") for m in json.loads(body).get("data", [])])
except Exception as exc:
    print("error", str(exc)[:150])

print("=== upstream /v1/chat deepseek-v4-pro")
st, body, dt = post("https://api.deepseek.com/v1/chat/completions",
                    {"model": "deepseek-v4-pro",
                     "messages": [{"role": "user", "content": "Say OK"}],
                     "max_tokens": 8}, headers={"Authorization": "Bearer " + KEY})
print("http", st, "%.2fs" % dt, body[:160].replace("\n", " "))

print("=== panel providers")
try:
    st, body = get(PANEL + "/config/providers")
    d = json.loads(body)
    for p in d.get("providers", []):
        if p.get("id") in ("deepseek", "ollama"):
            print("PROVIDER", p.get("id"), "| models:", list((p.get("models") or {}).keys()))
except Exception as exc:
    print("error", str(exc)[:150])

print("=== panel default models")
try:
    st, body = get(PANEL + "/config")
    d = json.loads(body)
    print({k: d.get(k) for k in ("model", "small_model") if k in d})
except Exception as exc:
    print("error", str(exc)[:150])

print("=== config file perms and mtime")
print(subprocess.run(["ls", "-l", "--time-style=+%Y-%m-%dT%H:%M",
                      "/root/.config/cyberstrike/cyberstrike.jsonc"],
                     capture_output=True, text=True).stdout.strip())

print("=== local small model reachable via ollama proxy")
st, body, dt = post("http://127.0.0.1:11435/v1/chat/completions",
                    {"model": "qwen-cyber-27b:latest",
                     "messages": [{"role": "user", "content": "Reply with one word: READY"}],
                     "max_tokens": 12})
txt = ""
try:
    txt = (json.loads(body).get("choices") or [{}])[0].get("message", {}).get("content", "")
except Exception:
    txt = body[:120]
print("http", st, "%.2fs" % dt, repr(txt.strip()[:60]))
