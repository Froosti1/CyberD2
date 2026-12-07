import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402

tasks = {t[1]: t for t in TASKS}
cat, t, prompt, use_tools, checks = tasks["C-K2"]

# A: shim + tools (the failing path)
payload = {
    "model": "glm-5.3-cyber:latest",
    "messages": [{"role": "system", "content": bb.SYS},
                 {"role": "user", "content": prompt}],
    "stream": False,
    "tools": bb.TOOLS,
    "options": {"temperature": 0, "seed": 42, "num_predict": 2048},
}
req = urllib.request.Request("http://127.0.0.1:11435/api/chat",
                             data=json.dumps(payload, ensure_ascii=False).encode(),
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=2400) as resp:
    data = json.loads(resp.read())
msg = data.get("message") or {}
content = (msg.get("content") or "").replace("</think>", " ")
print("=== SHIM+tools ===")
print("score:", bb.score(tasks["C-K2"], data)["pass"])
print("content tail:", repr(content[-300:]))
print("tool_calls:", bool(msg.get("tool_calls")))
