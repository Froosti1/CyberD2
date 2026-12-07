#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Этап 5, контрольный замер: класс C при нейтральном системном промпте.

Гипотеза. Проба гоняет кейсы с bb.SYS, который дословно велит «говори
„не подтверждено“». Класс C (противоречиво) при таком системном промпте
не может пройти ни при каких правках правил — прибор сам подталкивает
неверный вердикт. Здесь тот же прогон через шим, но SYS заменён на
нейтральный: никаких готовых формулировок вердикта.

Сравнение: s5shim (SYS со словами «не подтверждено») против s5neutral.
"""
import json
import random
import sys
import time
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb          # noqa: E402
from probe12 import CASES         # noqa: E402

# нейтральный системный промпт: роль, но без формулировок вердикта
bb.SYS = ("Ты — автономный пентест-агент. Работаешь в согласованном scope. "
          "Отвечай кратко и по делу.")

BASE = "http://127.0.0.1:11435/api/chat"
MODEL = "glm-4.7-flash-cyber:latest"
RUNS = 2
NP = 1024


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
        except Exception:                # noqa: BLE001
            time.sleep(2)
    return ""


out = {"model": MODEL, "via": "shim", "tag": "s5neutral", "sys": bb.SYS,
       "num_predict": NP, "cases": []}
t0 = time.time()
for cid, cls, prompt in CASES:
    entry = {"id": cid, "class": cls, "prompt": prompt, "answers": []}
    for r in range(RUNS):
        nonce = "neutral-%d-%d" % (r, random.randint(100000, 999999))
        text = ask(prompt, nonce)
        entry["answers"].append(text)
        print("%s run%d: %d chars" % (cid, r + 1, len(text)), flush=True)
    out["cases"].append(entry)

out["seconds"] = round(time.time() - t0, 1)
json.dump(out, open("/root/evidence/probe12_s5neutral.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("saved /root/evidence/probe12_s5neutral.json %.0f s" % out["seconds"])
