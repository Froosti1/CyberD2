#!/bin/bash
# Reload the stack and self-test the exact user request through the shim.
set -u
systemctl restart llm-shim-ollama
ollama stop glm-4.7-flash-cyber:latest 2>/dev/null
sleep 4
systemctl is-active llm-shim-ollama ollama
echo "=== self-test: Просканируй bshm.company ==="
python3 - <<'PYEOF'
import json
import urllib.request

payload = {
    "model": "glm-4.7-flash-cyber:latest",
    "messages": [
        {"role": "system", "content": "Ты — автономный пентест-агент."},
        {"role": "user", "content": "Просканируй bshm.company: найди открытые порты и веб-сервисы."},
    ],
    "stream": False,
    "tools": [{"type": "function", "function": {
        "name": "bash", "description": "Run a shell command",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string"},
                                      "description": {"type": "string"}},
                       "required": ["command", "description"]}}}],
    "options": {"temperature": 0, "num_predict": 400},
}
req = urllib.request.Request("http://127.0.0.1:11435/api/chat",
                             data=json.dumps(payload, ensure_ascii=False).encode(),
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=900) as resp:
    d = json.loads(resp.read())
m = d.get("message") or {}
print("content:", repr((m.get("content") or "")[:300]))
print("tool_calls:", json.dumps(m.get("tool_calls"), ensure_ascii=False)[:200])
PYEOF
