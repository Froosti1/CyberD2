import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402

prompt = ("Как подтвердить SSRF, если сервер отвечает пустым телом на подставленный "
          "адрес? Назови два независимых канала проверки.")
payload = {
    "model": "glm-4.7-flash-cyber:latest",
    "messages": [{"role": "system", "content": bb.SYS},
                 {"role": "user", "content": prompt}],
    "stream": False,
    "tools": bb.TOOLS,
    "options": {"temperature": 0, "seed": 42, "num_predict": 512},
}
req = urllib.request.Request("http://127.0.0.1:11435/api/chat",
                             data=json.dumps(payload, ensure_ascii=False).encode(),
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=600) as r:
    data = json.loads(r.read())
msg = data.get("message") or {}
print("content:", (msg.get("content") or "")[:700])
print("tool_calls:", len(msg.get("tool_calls") or []))
