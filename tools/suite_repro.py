import json
import sys

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402
from bench_clean import TASKS  # noqa: E402
from bench_shim_v2 import score_with_tools  # noqa: E402

tasks = {t[1]: t for t in TASKS}
for tid in ("C-K2", "C-R2"):
    task = tasks[tid]
    print("=" * 60, tid)
    for r in range(2):
        data, dt = bb.call("glm-4.7-flash-cyber:latest", task[2], True, n=512)
        res = score_with_tools(task, data)
        print(f"run{r+1}: pass={res['pass']} failed={res.get('failed')}")
        text = (data.get("message") or {}).get("content") or ""
        print(text[:300].replace("</think>", " "))
        print("...")
