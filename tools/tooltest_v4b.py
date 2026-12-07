import json, urllib.request

tools = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a shell command on the target host",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string", "description": "command to run"}},
            "required": ["command"],
        },
    },
}]

for model in ("glm-4.7-flash:latest", "glm-4.7-flash-ft:v4b"):
    body = json.dumps({
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": "You are a pentest agent. Use the bash tool for any command."},
            {"role": "user", "content": "Run the command: echo v4b-native"},
        ],
        "tools": tools,
    }).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=180))
        m = r.get("message", {})
        print("MODEL:", model)
        print("tool_calls:", json.dumps(m.get("tool_calls"), ensure_ascii=False)[:300])
        print("content:", (m.get("content") or "")[:200].replace("\n", " | "))
    except Exception as e:
        print("MODEL:", model, "ERROR", e)
    print("-" * 60)
