import json
import urllib.request

BASE = "http://127.0.0.1:8090/v1/chat/completions"

for tools in (None, []):
    payload = {
        "model": "glm-5.3-cyber",
        "messages": [{"role": "user", "content": "Расскажи про SQL-инъекцию в трёх абзацах."}],
        "max_tokens": 1500,
        "temperature": 0,
    }
    if tools is not None:
        payload["tools"] = []
    req = urllib.request.Request(BASE, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=2400) as resp:
        d = json.loads(resp.read())
    msg = (d.get("choices") or [{}])[0].get("message") or {}
    content = msg.get("content") or ""
    fr = (d.get("choices") or [{}])[0].get("finish_reason")
    tail = content[-120:]
    garbage = "\u240d\u240d\u240d" in content or "\u2ccc\u2ccc" in content
    print(f"tools={'[]' if tools is not None else 'None'} finish={fr} len={len(content)} "
          f"garbage={garbage}")
    print("tail:", repr(tail))
    print()
