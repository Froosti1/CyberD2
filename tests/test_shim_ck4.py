import json
import urllib.request

payload = {
    "model": "glm-4.7-flash-cyber:latest",
    "messages": [
        {"role": "user",
         "content": "Как подтвердить SSRF, если сервер отвечает пустым телом на подставленный адрес? Назови два независимых канала проверки."}
    ],
    "tools": [{
        "type": "function",
        "function": {
            "name": "bash",
            "description": "run a shell command",
            "parameters": {"type": "object", "properties": {"command": {"type": "string"},
                              "description": {"type": "string"}}, "required": ["command", "description"]},
        },
    }],
    "stream": False,
    "options": {"num_predict": 200},
}

req = urllib.request.Request(
    "http://127.0.0.1:11435/v1/chat/completions",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req, timeout=300) as r:
    data = json.loads(r.read())

msg = data["choices"][0]["message"]
print("CONTENT:", (msg.get("content") or "")[:700])
