import json
import urllib.request

BASE = "http://127.0.0.1:8090/v1/chat/completions"

payload = {
    "model": "glm-5.3-cyber",
    "messages": [{"role": "user", "content": "Расскажи про SQL-инъекцию в трёх абзацах."}],
    "max_tokens": 1500,
    "temperature": 0,
    "chat_template_kwargs": {"enable_thinking": False},
}
req = urllib.request.Request(BASE, data=json.dumps(payload).encode(),
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=2400) as resp:
    d = json.loads(resp.read())
msg = (d.get("choices") or [{}])[0].get("message") or {}
content = msg.get("content") or ""
fr = (d.get("choices") or [{}])[0].get("finish_reason")
reasoning = msg.get("reasoning_content") or ""
print(f"finish={fr} len={len(content)} reasoning_len={len(reasoning)}")
print("content head:", repr(content[:200]))
print("content tail:", repr(content[-120:]))
garbage = "\u240d\u240d\u240d" in content or "\u2ccc\u2ccc" in content
print("garbage:", garbage)
