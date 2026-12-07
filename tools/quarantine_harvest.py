#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Выносит из /root/datasets/harvest записи с выдуманными блокировками.

Каждая заражённая строка переносится в
/root/datasets/quarantine/harvest_contam/<исходный файл> без изменений;
исходный файл перезаписывается без этих строк, рядом остаётся .bak.
state.json.total_records приводится к фактическому числу чистых записей.
"""
import json
import os
import shutil
import sys
import time

HARVEST = "/root/datasets/harvest"
QDIR = "/root/datasets/quarantine/harvest_contam"
BAD = ("DEDUPE-GATE", "Повтор команды отклонён", "повторена более двух раз",
       "блокировка 12 часов", "инструменты отключены")


def main():
    os.makedirs(QDIR, exist_ok=True)
    moved = kept_total = 0
    summary = []
    for name in sorted(os.listdir(HARVEST)):
        if not (name.startswith("harvest-") and name.endswith(".jsonl")):
            continue
        path = os.path.join(HARVEST, name)
        lines = open(path, encoding="utf-8").read().splitlines()
        bad, good = [], []
        for line in lines:
            if not line.strip():
                continue
            if any(b in line for b in BAD):
                bad.append(line)
            else:
                good.append(line)
        if not bad:
            kept_total += len(good)
            continue
        shutil.copy2(path, path + ".bak-contam-" + time.strftime("%Y%m%d"))
        with open(os.path.join(QDIR, name), "a", encoding="utf-8") as fh:
            for line in bad:
                fh.write(line + "\n")
        with open(path, "w", encoding="utf-8") as fh:
            for line in good:
                fh.write(line + "\n")
        moved += len(bad)
        kept_total += len(good)
        summary.append((name, len(lines), len(bad), len(good)))

    state_path = os.path.join(HARVEST, "state.json")
    state = json.load(open(state_path, encoding="utf-8"))
    before = state.get("total_records")
    state["total_records"] = kept_total
    state["cleaned_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    state["quarantined"] = moved
    json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("перенесено в карантин:", moved)
    print("чистых записей на диске:", kept_total, "(было в state:", before, ")")
    for row in summary:
        print("  %s: было %d, карантин %d, осталось %d" % row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
