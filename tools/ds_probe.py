#!/usr/bin/env python3
"""Validate the DeepSeek key: model list, latency, throughput and tool-call support."""
import json
import time
import urllib.error
import urllib.request

KEY = open("/root/.ds.key").read().strip()
BASE = "https://api.deepseek.com"


def call(path, payload=None, timeout=90):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE + path, data=data, method="POST" if data else "GET",
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode()
            return resp.status, body, time.time() - t
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()[:400], time.time() - t
    except Exception as exc:
        return None, str(exc)[:200], time.time() - t


print("key_len:", len(KEY), "prefix:", KEY[:6] + "...")

status, body, dt = call("/models")
print("--- /models http=%s %.2fs" % (status, dt))
try:
    ids = [m.get("id") for m in json.loads(body).get("data", [])]
    print("models:", ids)
except Exception:
    print("raw:", body[:300])

for model in ("deepseek-chat", "deepseek-reasoner"):
    payload = {"model": model,
               "messages": [{"role": "user",
                             "content": "List five HTTP response headers, one per line, no prose."}],
               "max_tokens": 200, "stream": False}
    status, body, dt = call("/chat/completions", payload)
    if status != 200:
        print("--- %s http=%s %.2fs %s" % (model, status, dt, body[:160]))
        continue
    d = json.loads(body)
    usage = d.get("usage") or {}
    txt = (d.get("choices") or [{}])[0].get("message", {}).get("content", "")
    toks = usage.get("completion_tokens") or 0
    print("--- %s http=200 %.2fs completion_tokens=%d speed=%.1f tok/s"
          % (model, dt, toks, (toks / dt) if dt else 0))
    print("    sample:", txt.strip().splitlines()[:2])

TOOLS = [{"type": "function",
          "function": {"name": "bash",
                       "description": "Run a shell command on the target host.",
                       "parameters": {"type": "object",
                                      "properties": {"command": {"type": "string"}},
                                      "required": ["command"]}}}]
payload = {"model": "deepseek-chat",
           "messages": [{"role": "system", "content": "You are a pentest agent. Use tools."},
                        {"role": "user", "content": "Check the working directory. Use the bash tool."}],
           "tools": TOOLS, "tool_choice": "auto", "max_tokens": 200, "stream": False}
status, body, dt = call("/chat/completions", payload)
print("--- tool_call http=%s %.2fs" % (status, dt))
if status == 200:
    msg = (json.loads(body).get("choices") or [{}])[0].get("message", {})
    calls = msg.get("tool_calls") or []
    print("    calls:", [(c.get("function", {}).get("name"),
                          str(c.get("function", {}).get("arguments"))[:90]) for c in calls])
    print("    finish_reason:", (json.loads(body).get("choices") or [{}])[0].get("finish_reason"))
else:
    print("    body:", body[:200])
