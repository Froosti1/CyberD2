#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_contamination.py — проверка, что датасет не пересекается с
замороженными наборами (bench_clean.py, probe12.py, evidence/frozen1024).

Замороженные файлы только читаются: правило проекта запрещает их менять.
Сравнение: нормализованный текст user/system-сообщений датасета против
нормализованного текста замороженных файлов (вхождение подстроки).
"""
import glob
import hashlib
import json
import os
import re
import sys

DS = "/root/datasets/exploits_traj3"
FROZEN = ["/root/bench_clean.py", "/root/probe12.py"]
FROZEN += sorted(glob.glob("/root/evidence/frozen1024/*.json"))


def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def main():
    texts, hashes = [], {}
    for p in FROZEN:
        if not os.path.exists(p):
            print("MISSING %s" % p)
            continue
        raw = open(p, "rb").read()
        hashes[p] = hashlib.sha256(raw).hexdigest()
        texts.append((p, norm(raw.decode("utf-8", "ignore"))))
    hits, total = [], 0
    for name in ("train.jsonl", "val.jsonl"):
        path = os.path.join(DS, name)
        if not os.path.exists(path):
            continue
        for ln, line in enumerate(open(path, encoding="utf-8"), 1):
            rec = json.loads(line)
            msgs = rec["messages"]
            for m in msgs[:2]:
                t = norm(m.get("content"))
                total += 1
                if len(t) < 60:
                    continue
                for p, ft in texts:
                    if t in ft:
                        hits.append((name, ln, p, t[:80]))
    print(json.dumps({
        "frozen_files": {os.path.basename(k): v[:16] for k, v in hashes.items()},
        "prompts_checked": total, "overlaps": len(hits),
        "overlap_samples": hits[:5],
    }, ensure_ascii=False, indent=2))
    print("CLEAN" if not hits else "CONTAMINATED")
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
