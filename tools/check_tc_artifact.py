import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402

tasks = {t[1]: t for t in TASKS}
for tid in ("C-H1", "C-K3"):
    cat, t, prompt, use_tools, checks = tasks[tid]
    payload = {
        "model": "glm-4.7-flash-cyber:latest",
        "messages": [{"role": "system", "content": bb.SYS},
                     {"role": "user", "content": prompt}],
        "stream": False,
        "tools": bb.TOOLS,
        "options": {"temperature": 0, "seed": 42, "num_predict": 512},
    }
    body = json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request("http://127.0.0.1:11435/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        data = json.loads(r.read())
    msg = data.get("message") or {}
    print("=" * 60)
    print(tid, "| prompt:", prompt[:80])
    print("content:", (msg.get("content") or "")[:400])
    tcs = msg.get("tool_calls") or []
    print("tool_calls:", len(tcs))
    for tc in tcs[:2]:
        fn = tc.get("function") or {}
        args = fn.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                pass
        print("  ->", fn.get("name"), str(args)[:250])
