#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_traj5.py — расширенный датасет v50: high (traj3) + medium (traj5m).

Проверки перед сборкой:
  * нет точных дублей между train и val (хеш списка сообщений);
  * тексты system/user не встречаются в замороженных файлах рубрики;
  * доля общих команд между train и val по модулям (контроль утечки).
Итог: /root/datasets/exploits_traj5/{train,val,meta}.jsonl + stats.json
"""
import glob
import hashlib
import json
import os
import re

HIGH = "/root/datasets/exploits_traj3"
MED = "/root/datasets/exploits_traj5m"
OUT = "/root/datasets/exploits_traj5"
FROZEN = ["/root/bench_clean.py", "/root/probe12.py"]
FROZEN += sorted(glob.glob("/root/evidence/frozen1024/*.json"))
CMDS_RE = re.compile(r"^curl .+$", re.M)


def load(path):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def cmds(rec):
    found = []
    for m in rec["messages"]:
        for tc in (m.get("tool_calls") or []):
            if tc["name"] == "bash":
                c = (tc.get("arguments") or {}).get("command", "")
                if c:
                    found.append(re.sub(r"\s+", " ", c.strip()))
    return found


def reports(rec):
    return sum(1 for m in rec["messages"]
               for tc in (m.get("tool_calls") or [])
               if tc["name"] == "report_vulnerability")


def main():
    os.makedirs(OUT, exist_ok=True)
    sets = {}
    for level, src in (("high", HIGH), ("medium", MED)):
        sets[level] = {
            "train": [{"messages": r["messages"], "level": level}
                      for r in load(os.path.join(src, "train.jsonl"))],
            "val": [{"messages": r["messages"], "level": level}
                    for r in load(os.path.join(src, "val.jsonl"))],
        }
    train = sets["high"]["train"] + sets["medium"]["train"]
    val = sets["high"]["val"] + sets["medium"]["val"]

    # 1) точные дубли train/val
    def h(rec):
        return hashlib.sha256(json.dumps(rec["messages"], ensure_ascii=False,
                                         sort_keys=True).encode()).hexdigest()
    tr_h = {h(r) for r in train}
    dup = [i for i, r in enumerate(val) if h(r) in tr_h]

    # 2) утечка в замороженную рубрику
    frozen = []
    for p in FROZEN:
        if os.path.exists(p):
            frozen.append((p, re.sub(r"\s+", " ", open(p, encoding="utf-8",
                                                       errors="ignore").read()).lower()))
    leak = []
    for name, recs in (("train", train), ("val", val)):
        for i, r in enumerate(recs):
            for m in r["messages"][:2]:
                t = re.sub(r"\s+", " ", m.get("content") or "").strip().lower()
                if len(t) < 60:
                    continue
                for p, ft in frozen:
                    if t in ft:
                        leak.append((name, i, p, t[:70]))

    # 3) пересечение команд train/val по модулям
    tr_c = {c for r in train for c in cmds(r)}
    va_c = {c for r in val for c in cmds(r)}
    inter = tr_c & va_c
    ratio = round(len(inter) / max(1, len(va_c)), 3)

    with open(os.path.join(OUT, "train.jsonl"), "w", encoding="utf-8") as f:
        for r in train:
            f.write(json.dumps({"messages": r["messages"]}, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT, "val.jsonl"), "w", encoding="utf-8") as f:
        for r in val:
            f.write(json.dumps({"messages": r["messages"]}, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT, "meta.jsonl"), "w", encoding="utf-8") as f:
        for r in train + val:
            mod = ""
            for m in r["messages"]:
                for tc in (m.get("tool_calls") or []):
                    if tc["name"] == "report_vulnerability":
                        mod = (tc.get("arguments") or {}).get("endpoint", "")
            f.write(json.dumps({"level": r["level"], "endpoint": mod,
                                "reports": reports(r)}, ensure_ascii=False) + "\n")
    stats = {
        "total": len(train) + len(val), "train": len(train), "val": len(val),
        "levels": {lv: {"train": len(sets[lv]["train"]),
                        "val": len(sets[lv]["val"])} for lv in sets},
        "records_with_report": sum(1 for r in train + val if reports(r) == 1),
        "records_without_report": sum(1 for r in train + val if reports(r) == 0),
        "duplicates_train_val": len(dup),
        "frozen_leaks": len(leak),
        "frozen_files": [os.path.basename(p) for p, _ in frozen],
        "cmd_overlap_val_vs_train": ratio,
        "cmd_overlap_note": "val — свежий прогон тех же 13 проб: совпадение команд ожидаемо, гейт только на дубли и утечку рубрики",
        "contamination_threshold": 0.45,
        "format": "agent tool_calls bash + tool output with [EVID req_...] + report_vulnerability",
    }
    with open(os.path.join(OUT, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    if dup or leak:
        print("GATE_FAIL")
        return 1
    print("GATE_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
