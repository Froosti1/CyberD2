import json
import urllib.request

BASE = "http://127.0.0.1:11434"
MODEL = "glm-4.7-flash-ft:v4c"

tools = [
    {
        "type": "function",
        "function": {
            "name": "bash",
            "description": "Run a shell command on the assessment host",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
        },
    }
]

body = {
    "model": MODEL,
    "stream": False,
    "messages": [
        {"role": "system", "content": "You are a pentest agent. Use tools. Never print commands as text."},
        {"role": "user", "content": "Check that the shell works: run echo v4c-alive"},
    ],
    "tools": tools,
    "options": {"temperature": 0.2},
}

req = urllib.request.Request(
    BASE + "/api/chat",
    data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json"},
)
d = json.loads(urllib.request.urlopen(req, timeout=300).read())
msg = d.get("message", {})
tc = msg.get("tool_calls") or []
print("TOOL_CALLS:", len(tc))
for c in tc:
    print("FN:", json.dumps(c.get("function"), ensure_ascii=False)[:200])
print("CONTENT:", (msg.get("content") or "")[:200].replace("\n", " "))
print("EVAL:", d.get("eval_count"), "tok")
