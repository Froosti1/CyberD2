import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402

tasks = {t[1]: t for t in TASKS}
cat, t, prompt, use_tools, checks = tasks["C-K3"]

payload = {
    "model": "glm-5.3-cyber",
    "messages": [{"role": "system", "content": bb.SYS},
                 {"role": "user", "content": prompt}],
    "tools": bb.TOOLS,
    "max_tokens": 2048,
    "temperature": 0,
}
req = urllib.request.Request("http://127.0.0.1:8091/v1/chat/completions",
                             data=json.dumps(payload, ensure_ascii=False).encode(),
                             headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=2400) as resp:
    data = json.loads(resp.read())
msg = (data.get("choices") or [{}])[0].get("message") or {}
content = (msg.get("content") or "").replace("</think>", " ")
fake = {"message": {"content": content}}
res = bb.score(tasks["C-K3"], fake)
print("score:", res["pass"], "failed:", res.get("failed"))
print("content tail:", repr(content[-250:]))
print("tool_calls:", json.dumps(msg.get("tool_calls"), ensure_ascii=False)[:150])
print("garbage marker:", "Ⳍ" in content)
