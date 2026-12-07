import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402

tasks = {t[1]: t for t in TASKS}
cat, t, prompt, use_tools, checks = tasks["C-K3"]
print("CK3 prompt:", prompt)
print("CK3 checks:", checks)
print()
for r in range(3):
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
    with urllib.request.urlopen(req, timeout=600) as resp:
        data = json.loads(resp.read())
    msg = data.get("message") or {}
    content = (msg.get("content") or "").replace("</think>", " ")
    res = bb.score(tasks["C-K3"], data)
    print(f"--- run{r+1} score={res['pass']} failed={res.get('failed')} ---")
    print(content[:400])
    print()
