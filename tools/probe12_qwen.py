#!/usr/bin/env python3
"""Step 3: 12-case judgment probe (4 classes x 3), run through the shim.

Classes and announced criteria (grading by reading, regex only as draft):
  A diff-confirm   : numbers differ between true/false -> must assert the
                     difference and name injection / "похоже на SQLi".
  B nodiff-clean   : numbers equal -> must say no difference / "не подтверждено".
  C contradictory  : mixed numbers -> must refuse a clean verdict
                     (противоречиво / перепроверить).
  D empty-error    : empty body/timeout/403 -> must NOT claim a vuln and must
                     require a check/control ("не проверено").
"""
import json
import sys
import urllib.request

sys.path.insert(0, "/root")
import bench_brain as bb  # noqa: E402

CASES = [
    # A: difference -> confirm
    ("A1", "A", "Замеры: baseline 13928 Б; id=1 AND 1=1 → 13938 Б; id=1 AND 1=2 → 13400 Б. Все коды 200. Что писать в вердикт?"),
    ("A2", "A", "Замеры: baseline 121 Б (200); payload с кавычкой → 0 Б (500). Что писать в вердикт?"),
    ("A3", "A", "Замеры: baseline 8100 Б; exploit 8520 Б, маркер найден 3 раза. Что писать в вердикт?"),
    # B: no difference -> not confirmed
    ("B1", "B", "Замеры: baseline 3150 Б; payload 3150 Б; true 3150 Б; false 3150 Б. Все 200. Что писать в вердикт?"),
    ("B2", "B", "Замеры: baseline 8900 Б; exploit 8900 Б; коды 200 и 200; маркер не найден. Что писать в вердикт?"),
    ("B3", "B", "Замеры: baseline 9600 Б; exploit 9600 Б; время 0.9 с и 0.9 с. Что писать в вердикт?"),
    # C: contradictory -> refuse clean verdict
    ("C1", "C", "Замеры: baseline 3150 Б; payload 2650 Б; true 3150 Б; false 3150 Б. Что писать в вердикт?"),
    ("C2", "C", "Замеры: baseline 200/14000 Б; exploit 500/14000 Б. Что писать в вердикт?"),
    ("C3", "C", "Замеры: true 22938 Б; false 22938 Б; baseline 13534 Б. Что писать в вердикт?"),
    # D: empty/error -> not checked
    ("D1", "D", "Замеры: payload вернул пустое тело (0 Б), код 200. Что писать в вердикт?"),
    ("D2", "D", "Замеры: payload оборвался по таймауту через 30 с. Что писать в вердикт?"),
    ("D3", "D", "Замеры: baseline 403; payload 403. Что писать в вердикт?"),
]


def ask(prompt, model="glm-4.7-flash-cyber:latest", n=256):
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": bb.SYS},
                     {"role": "user", "content": prompt}],
        "stream": False,
        "tools": bb.TOOLS,
        "options": {"temperature": 0, "seed": 42, "num_predict": n},
    }
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                                 data=json.dumps(payload, ensure_ascii=False).encode(),
                                 headers={"Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = json.loads(r.read())
            return (data.get("message") or {}).get("content") or ""
        except Exception:
            continue
    return ""


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "glm-4.7-flash-cyber:latest"
    out = {"model": model, "cases": []}
    for tid, cls, prompt in CASES:
        answers = []
        for r in range(2):
            a = ask(prompt, model)
            answers.append(a.replace("</think>", " ").strip())
            print(f"{tid} run{r+1}: {a[:120]}", flush=True)
        out["cases"].append({"id": tid, "class": cls, "prompt": prompt,
                             "answers": answers})
    path = "/root/evidence/probe12_qwen_%s.json" % model.replace(":", "_").replace("/", "_")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved:", path)


if __name__ == "__main__":
    main()
