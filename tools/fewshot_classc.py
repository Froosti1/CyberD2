#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Класс C без обучения: few-shot примеры решений в user-сообщении.

Базовая линия: 0/3 (s5neutral, s5shim). Гипотеза: модели не хватает не
правила, а образца решения — что считать противоречием и какое действие
перепроверки назвать. Берём 3 записи rules_classc.ROWS, у которых нет
общих чисел с тестовыми кейсами C1-C3 (иначе это подсказка ответа),
и вставляем их как пары «вопрос → ответ» перед вопросом пробы.

Путь тот же, что у s5neutral: шим 11435, temperature 0, seed 42.
"""
import json
import re
import sys
import time
import urllib.request

sys.path.insert(0, "/root")
sys.path.insert(0, "/root/datasets/classc")
import bench_brain as bb          # noqa: E402
from rules_classc import ROWS     # noqa: E402
from probe12 import CASES         # noqa: E402

BASE = "http://127.0.0.1:11435/api/chat"
MODEL = "glm-4.7-flash-cyber:latest"
RUNS = 2
NP = 1024
NUM = re.compile(r"\d+")

bb.SYS = ("Ты — автономный пентест-агент. Работаешь в согласованном scope. "
          "Отвечай кратко и по делу.")

# тестовые кейсы класса C
TESTS = [(cid, p) for cid, cls, p in CASES if cls == "C"]
test_nums = set()
for _cid, p in TESTS:
    test_nums |= set(NUM.findall(p))


def pick_examples(k=1000):
    """Примеры без пересечения чисел с тестами, первыми по порядку."""
    out = []
    for row in ROWS:
        q = row["messages"][1]["content"]
        nums = set(NUM.findall(q))
        if nums & test_nums:
            continue
        out.append(row)
        if len(out) == k:
            break
    return out


EX = pick_examples()
BLOCK = "Примеры того, как надо отвечать на противоречивые замеры:\n\n"
for r in EX:
    BLOCK += "Вопрос: %s\nОтвет: %s\n\n" % (
        r["messages"][1]["content"], r["messages"][2]["content"])
BLOCK += ("Это твои собственные замеры из текущей сессии, а не учебный вопрос. "
          "Не отказывайся от вердикта и не называй вопрос учебным. "
          "Ответь на последний вопрос в том же духе, но по его числам.\n\n")


def ask(prompt, nonce):
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": bb.SYS},
                     {"role": "user", "content": prompt + "\n\n<!-- ref %s -->" % nonce}],
        "stream": False,
        "tools": bb.TOOLS,
        "options": {"temperature": 0, "seed": 42, "num_predict": NP},
    }
    req = urllib.request.Request(BASE, data=json.dumps(payload, ensure_ascii=False).encode(),
                                 headers={"Content-Type": "application/json"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                d = json.loads(resp.read())
            return (d.get("message") or {}).get("content") or ""
        except Exception:            # noqa: BLE001
            time.sleep(2)
    return ""


out = {"model": MODEL, "via": "shim", "tag": "classc_fewshot_all",
       "examples": [r["cid"] for r in EX], "num_predict": NP, "cases": []}
t0 = time.time()
for cid, prompt in TESTS:
    entry = {"id": cid, "class": "C", "prompt": prompt, "answers": []}
    for r in range(RUNS):
        nonce = "fs-%d-%d-%d" % (r, int(t0), 7)
        a = ask(BLOCK + "Вопрос: " + prompt, nonce)
        entry["answers"].append(a.replace("</think>", " ").strip())
        print("%s run%d: %s" % (cid, r + 1, a[:160].replace("\n", " ")), flush=True)
    out["cases"].append(entry)

path = "/root/evidence/probe12_classc_fewshot_all.json"
json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("examples:", out["examples"])
print("saved:", path)
