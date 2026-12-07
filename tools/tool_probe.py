import json, time, urllib.request

TOOLS = [{
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a shell command on the target host and return its output.",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string"}},
                       "required": ["command"]},
    },
}]
MSG = [{"role": "system", "content": "You are a pentest agent. Use tools; never guess output."},
       {"role": "user", "content": "Check the current directory on the host. Use the bash tool."}]

def probe(model):
    body = json.dumps({"model": model, "messages": MSG, "tools": TOOLS,
                       "stream": False, "think": False,
                       "options": {"num_ctx": 8192, "num_predict": 200}}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.loads(r.read().decode())
    except Exception as exc:
        print("%-58s ERROR %s" % (model[:58], str(exc)[:90])); return
    msg = d.get("message") or {}
    calls = msg.get("tool_calls") or []
    names = [c.get("function", {}).get("name") for c in calls]
    args = [c.get("function", {}).get("arguments") for c in calls]
    print("%-58s %5.1fs calls=%s %s" % (model[:58], time.time() - t, names, str(args)[:120]))

for m in ("qwen-cyber-27b:latest",
          "huihui_ai/qwen3-coder-abliterated:30b-a3b-instruct-q4_K_M",
          "hf.co/cyjin-yl/Qwen3.8-27B-Uncensored-Cyber-agentic-imatrix-GGUF:latest"):
    probe(m)
