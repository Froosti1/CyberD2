import json
import re
import sys

sys.path.insert(0, "/root")
from bench_clean import TASKS  # noqa: E402


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"[^a-zа-я0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def grams(s, n=8):
    s = norm(s)
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


bench_texts = [(t[1] if len(t) > 1 else "?", " ".join(str(x) for x in t if isinstance(x, str))) for t in TASKS]

worst = []
n = 0
for line in open("/root/datasets/sft25/train.jsonl", encoding="utf-8"):
    line = line.strip()
    if not line:
        continue
    r = json.loads(line)
    if r.get("kind") != "hf-toolqa":
        continue
    n += 1
    user = r["messages"][1]["content"]
    g1 = grams(user)
    for tid, btext in bench_texts:
        s = jaccard(g1, grams(btext))
        worst.append((s, tid, user[:70]))

worst.sort(reverse=True)
print("hf-toolqa records:", n)
print("top overlaps:")
for s, tid, u in worst[:4]:
    print(f"  {s:.2f}  {tid}  {u}")
print("max:", round(worst[0][0], 3))
