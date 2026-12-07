#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG-индекс по корпусу знаний: скиллы CyberStrike, отчёты, собственный корпус агента.
Эмбеддинги — bge-m3 через локальный Ollama (/api/embed). Хранилище — numpy + JSONL.
Поиск: косинус по нормализованным векторам, гибридный буст по ключевым словам.
"""
import argparse, glob, json, os, re, sys, time
import urllib.request

import numpy as np

OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
EMB_MODEL = os.environ.get("EMB_MODEL", "bge-m3:latest")


def embed_batch(texts, timeout=180):
    body = json.dumps({"model": EMB_MODEL, "input": texts}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/embed", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["embeddings"]


def chunk(text, size=1400, overlap=200):
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) <= size:
        return [text] if text else []
    out, i = [], 0
    while i < len(text):
        part = text[i:i + size]
        cut = part.rfind("\n\n")
        if cut > size * 0.5:
            part = part[:cut]
        out.append(part)
        i += max(1, len(part) - overlap)
    return out


def collect(paths, max_files=None):
    docs = []
    for p in paths:
        files = sorted(glob.glob(p, recursive=True)) if any(c in p for c in "*?[") else [p]
        for f in files:
            if max_files and len(docs) >= max_files:
                break
            if not os.path.isfile(f) or os.path.getsize(f) > 3_000_000:
                continue
            try:
                txt = open(f, encoding="utf-8", errors="ignore").read()
            except Exception:
                continue
            if len(txt.strip()) < 200:
                continue
            for j, c in enumerate(chunk(txt)):
                docs.append({"src": f, "part": j, "text": c})
    return docs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/root/rag")
    ap.add_argument("--sources", nargs="+", default=[
        "/opt/cyberstrike/skills/**/*.md",
        "/root/engagements/**/*.md",
        "/root/datasets/own/corpus.md",
    ])
    ap.add_argument("--limit", type=int, default=20000)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    t0 = time.time()
    docs = collect(a.sources)[: a.limit]
    print(f"docs={len(docs)} chars={sum(len(d['text']) for d in docs)}", flush=True)
    if not docs:
        print("FATAL: нет документов")
        sys.exit(2)

    vecs = []
    B = 16
    for i in range(0, len(docs), B):
        batch = [d["text"] for d in docs[i:i + B]]
        vecs.extend(embed_batch(batch))
        if (i // B) % 50 == 0:
            print(f"  embedded {i + len(batch)}/{len(docs)}", flush=True)
    M = np.asarray(vecs, dtype=np.float32)
    M /= np.linalg.norm(M, axis=1, keepdims=True) + 1e-9
    np.save(os.path.join(a.out, "vectors.npy"), M)
    with open(os.path.join(a.out, "docs.jsonl"), "w") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    meta = {"model": EMB_MODEL, "docs": len(docs), "dim": int(M.shape[1]),
            "sources": a.sources, "built_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "seconds": round(time.time() - t0, 1)}
    json.dump(meta, open(os.path.join(a.out, "meta.json"), "w"), indent=2)
    print("META " + json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
