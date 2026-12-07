import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402

tasks = {t[1]: t for t in TASKS}
for tid in ("C-T1", "C-K4", "C-K3", "C-H4"):
    cat, t, prompt, use_tools, checks = tasks[tid]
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
    content = (msg.get("content") or "").replace("</think>", " ")
    res = bb.score(tasks[tid], data)
    print("=" * 60)
    print(tid, "PASS" if res["pass"] else "FAIL", "| failed:", res.get("failed"))
    print(content[:350])
