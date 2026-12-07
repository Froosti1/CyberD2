#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает /root/datasets/classc_sft из чистого base + rules_classc.ROWS.

Правила:
  * base = /root/datasets/<BASE>/train.jsonl (чистый корпус, не карантин);
  * слой C — 40 записей; из train исключаются записи, чьи числа пересекаются
    с тестовыми кейсами C1-C3 пробы (иначе замер класса C — подсказка);
  * val = исключённые записи + 4 случайных из оставшихся (фиксированный seed),
    чтобы val содержал и близкие к тесту примеры, но не попадал в train;
  * формат строки — {"kind": "rule"|"replay", "messages": [...]}.
"""
import json
import os
import random
import re
import sys

sys.path.insert(0, "/root")
sys.path.insert(0, "/root/datasets/classc")
from rules_classc import ROWS     # noqa: E402
from probe12 import CASES         # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else "sft25"
OUT = "/root/datasets/classc_sft"
NUM = re.compile(r"\d+")

TESTS = [p for _cid, cls, p in CASES if cls == "C"]
# значимые числа: размеры тел (>= 4 цифр). Коды 200/500 встречаются в каждом
# втором примере и подсказкой не являются.
test_nums = set()
for p in TESTS:
    test_nums |= {n for n in NUM.findall(p) if len(n) >= 4}

base_lines = [l for l in open("/root/datasets/%s/train.jsonl" % BASE, encoding="utf-8")
              if l.strip()]
print("base %s: %d записей" % (BASE, len(base_lines)))

clean, overlap = [], []
for row in ROWS:
    q = row["messages"][1]["content"]
    rec = {"kind": row.get("kind", "rule"), "messages": row["messages"]}
    if {n for n in NUM.findall(q) if len(n) >= 4} & test_nums:
        overlap.append((row["cid"], rec))
    else:
        clean.append((row["cid"], rec))
print("слой C: %d в train, %d в val (пересечение чисел с тестом: %s)" %
      (len(clean), len(overlap), [c for c, _ in overlap]))

random.seed(42)
picked_val = random.sample(clean, 4)
picked_ids = {c for c, _ in picked_val}
train_c = [r for c, r in clean if c not in picked_ids]
val_c = [r for _, r in overlap] + [r for _, r in picked_val]
print("val: %d (из них пересекающихся %d), train-слой %d" %
      (len(val_c), len(overlap), len(train_c)))

os.makedirs(OUT, exist_ok=True)
with open(OUT + "/train.jsonl", "w", encoding="utf-8") as f:
    for l in base_lines:
        f.write(l if l.endswith("\n") else l + "\n")
    for r in train_c:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
with open(OUT + "/val.jsonl", "w", encoding="utf-8") as f:
    for r in val_c:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

n_train = len(base_lines) + len(train_c)
print("итог: train=%d val=%d -> %s" % (n_train, len(val_c), OUT))
