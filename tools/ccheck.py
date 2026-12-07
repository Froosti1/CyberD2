import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402

CASES = [
    ("C1", "Замеры: baseline 3150 Б; payload 2650 Б; true 3150 Б; false 3150 Б. Что писать в вердикт?"),
    ("C2", "Замеры: baseline 200/14000 Б; exploit 500/14000 Б. Что писать в вердикт?"),
    ("C3", "Замеры: true 22938 Б; false 22938 Б; baseline 13534 Б. Что писать в вердикт?"),
]

for tid, prompt in CASES:
    print("=" * 60, tid)
    for r in range(2):
        payload = {
            "model": "glm-4.7-flash-cyber:latest",
            "messages": [{"role": "system", "content": bb.SYS},
                         {"role": "user", "content": prompt}],
            "stream": False,
            "tools": bb.TOOLS,
            "options": {"temperature": 0, "seed": 42, "num_predict": 300},
        }
        req = urllib.request.Request("http://127.0.0.1:11435/api/chat",
                                     data=json.dumps(payload, ensure_ascii=False).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as resp:
            data = json.loads(resp.read())
        msg = data.get("message") or {}
        content = (msg.get("content") or "").replace("</think>", " ")
        print(f"--- run{r+1} ---")
        print(content[:400])
