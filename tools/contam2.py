import json, os, re, sys
sys.path.insert(0, "/root")
import bench_brain as bb

def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"[^a-zа-я0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def grams(s, n=8):
    s = norm(s)
    return {s[i:i+n] for i in range(max(0, len(s)-n+1))}

def jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0

bench = [(t[1], t[2]) for t in bb.TASKS]
print("задач прибора:", len(bench))
corp = []
for d in ("sft19", "sft13", "sft20"):
    for fn in ("train.jsonl", "val.jsonl"):
        p = "/root/datasets/%s/%s" % (d, fn)
        if not os.path.exists(p):
            continue
        for line in open(p, encoding="utf-8"):
            try:
                r = json.loads(line)
            except Exception:
                continue
            for m in r.get("messages", []):
                if m.get("role") == "user":
                    corp.append((d, str(m.get("content"))))
                    break
print("вопросов в корпусах:", len(corp))

bg = {tid: grams(q) for tid, q in bench}
worst = {tid: (0.0, "", "") for tid, _ in bench}
hits = []
for src, q in corp:
    g = grams(q); nq = norm(q)
    for tid, bq in bench:
        j = jac(bg[tid], g)
        if j > worst[tid][0]:
            worst[tid] = (j, src, nq[:80])
        if j >= 0.55 or (len(nq) > 40 and nq in norm(bq)):
            hits.append((tid, round(j, 2), src, nq[:100]))

print("\nблизость задач прибора к корпусам:")
for tid, (j, src, frag) in sorted(worst.items(), key=lambda kv: -kv[1][0]):
    flag = "DUPLICATE" if j >= 0.55 else ("suspicious" if j >= 0.30 else "ok")
    print("  %-4s %5.2f %-12s %-11s %s" % (tid, j, flag, src, frag))
dup = sum(1 for j, _, _ in worst.values() if j >= 0.55)
sus = sum(1 for j, _, _ in worst.values() if 0.30 <= j < 0.55)
print("\nитог: дублей %d, подозрительных %d, чистых %d из %d" % (dup, sus, len(bench)-dup-sus, len(bench)))
if hits:
    print("совпадения:")
    for h in hits[:10]:
        print("  ", h)
