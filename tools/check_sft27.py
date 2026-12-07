#!/usr/bin/env python3
"""Contamination check for sft27-expert: bench (frozen 20 tasks) + probe12 cases."""
import json
import re
import sys

sys.path.insert(0, "/root")
from bench_clean import TASKS  # noqa: E402

BENCH_DIRS = ["/root/evidence/frozen1024"]
CORPUS = "/root/datasets/sft27/train.jsonl"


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


def bench_questions():
    out = []
    for t in TASKS:
        out.append(t[2])
    return out


def probe_questions():
    d = json.load(open("/root/evidence/probe12_glm-4.7-flash-cyber_latest.json", encoding="utf-8"))
    out = []
    for c in d["cases"]:
        out.append(c.get("prompt") or "")
    return out


def main():
    recs = [json.loads(l) for l in open(CORPUS, encoding="utf-8")]
    corpus_texts = []
    for r in recs:
        blob = []
        for m in r.get("messages", []):
            blob.append(m.get("content") or "")
            for tc in m.get("tool_calls") or []:
                blob.append(json.dumps(tc.get("function"), ensure_ascii=False))
        corpus_texts.append(" ".join(blob))

    instruments = {"bench": bench_questions(), "probe12": probe_questions()}
    worst = 0.0
    for name, qs in instruments.items():
        for q in qs:
            qg = grams(q)
            for i, ct in enumerate(corpus_texts):
                j = jaccard(qg, grams(ct))
                if j > worst:
                    worst = j
                if j > 0.30:
                    print(f"[{name}] J={j:.2f} rec#{i}: q={q[:70]!r}")
    print(f"max Jaccard vs instruments: {worst:.3f} (порог 0.30 подозрительно, 0.55 дубль)")
    print("ОК: загрязнения нет" if worst < 0.30 else "ВНИМАНИЕ: пересечения выше порога")


if __name__ == "__main__":
    main()
