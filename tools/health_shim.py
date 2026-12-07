#!/usr/bin/env python3
"""Короткая проверка: шим принимает chat/completions и отвечает 200."""
import json
import urllib.request

payload = {
    "model": "glm-4.7-flash-cyber:latest",
    "messages": [{"role": "user", "content": "ответь одним словом: ok"}],
    "max_tokens": 8,
    "stream": False,
}
req = urllib.request.Request(
    "http://127.0.0.1:11435/v1/chat/completions",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read().decode("utf-8", "replace")
        print("HTTP", r.status, "len", len(body))
        try:
            d = json.loads(body)
            msg = d.get("choices", [{}])[0].get("message", {})
            print("content:", str(msg.get("content"))[:80])
            print("tool_calls:", len(msg.get("tool_calls") or []))
        except Exception:
            print(body[:300])
except Exception as exc:  # noqa: BLE001
    print("FAIL", type(exc).__name__, exc)
