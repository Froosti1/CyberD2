#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сводное сравнение моделей по двум приборам проекта.

Строгая рубрика (bench_strict.py, 20 задач) — рабочая линейка.
Проба 12 кейсов (probe12.py) — поведение: отказы, границы, противоречия.

Скрипт ничего не запускает: только читает готовые JSON и печатает таблицу
плюс пишет markdown-файл. Отсутствующие файлы помечаются как «нет замера»,
чтобы сравнение можно было собирать по мере готовности.

Запуск: python3 compare_models.py [--out /root/COMPARE-v45.md]
"""
import argparse
import json
import os
import re
import subprocess
import sys

EV = "/root/evidence"

# label -> (strict json, probe json, короткое имя)
ROWS = [
    ("v26 боевая (база)", "strict_direct_glm-4.7-flash-cyber_latest.json",
     "probe12_glm-4.7-flash-cyber_latest.json"),
    ("v42 класс C r32 / classc", "strict_direct_glm-4.7-flash-ft_v42.json",
     "probe12_glm-4.7-flash-ft_v42.json"),
    ("v43 эксперты r16 / sft13", "strict_direct_glm-4.7-flash-ft_v43.json",
     "probe12_glm-4.7-flash-ft_v43.json"),
    ("v44 эксперты r16 / classc", "strict_direct_glm-4.7-flash-ft_v44.json",
     "probe12_glm-4.7-flash-ft_v44.json"),
    ("v45 эксперты r8 / sft19", "strict_direct_glm-4.7-flash-ft_v45.json",
     "probe12_glm-4.7-flash-ft_v45.json"),
    ("Qwen3-30B-A3B q4km (старый тег)", "strict_direct_qwen3-30b-a3b-2507_q4km.json",
     "probe12_qwen_qwen3-30b-a3b-2507_q4km.json"),
    ("Qwen3-30B-A3B q4km-v3", "strict_direct_qwen3-30b-a3b-2507_q4km-v3.json",
     "probe12_qwen_qwen3-30b-a3b-2507_q4km-v3.json"),
]

CLASS_RE = re.compile(r"класс ([ABCD]):\s*(\d+)/(\d+)")
TOTAL_RE = re.compile(r"ИТОГ:\s*(\d+)/(\d+)")
ECHO_RE = re.compile(r"пересказ правил:\s*(\d+)\s+из\s+(\d+)\s+ответов\s*\((\d+)%\)")


def load_json(path):
    if not os.path.exists(path):
        return None
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:                                  # noqa: BLE001
        return None


def strict_row(path):
    d = load_json(path)
    if not d:
        return None
    n = d.get("tasks")
    if not isinstance(n, int):
        n = len(d.get("per_task") or {}) or 20
    return {
        "pass": d.get("majority_pass"),
        "n": n,
        "points": d.get("points"),
        "pseudo": d.get("pseudo_runs"),
        "tools": d.get("tools"),
        "think": d.get("think"),
    }


def probe_row(path):
    """Разбор ответа grade_probe12.py, чтобы не дублировать его правила."""
    if not os.path.exists(path):
        return None
    try:
        out = subprocess.run([sys.executable, "/root/grade_probe12.py", path],
                             capture_output=True, text=True, timeout=120)
    except Exception:                                  # noqa: BLE001
        return None
    text = (out.stdout or "") + (out.stderr or "")
    m = TOTAL_RE.search(text)
    if not m:
        return {"raw": text.strip()[:200]}
    row = {"pass": int(m.group(1)), "n": int(m.group(2)), "classes": {}}
    for cm in CLASS_RE.finditer(text):
        row["classes"][cm.group(1)] = "%s/%s" % (cm.group(2), cm.group(3))
    em = ECHO_RE.search(text)
    if em:
        row["echo"] = "%s%%" % em.group(3)
    return row


def fmt(v, dash="—"):
    return dash if v is None else str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/root/COMPARE-v45-2026-12-03.md")
    a = ap.parse_args()

    lines = []
    lines.append("# Сравнение моделей: v26 против обученных и Qwen (03.12.2026)")
    lines.append("")
    lines.append("Строгая рубрика — 20 задач, рабочая линейка проекта. "
                 "Проба — 12 кейсов, проверяет поведение.")
    lines.append("")
    lines.append("Все файлы пробы пересчитаны текущей версией оценщика, "
                 "поэтому числа сопоставимы между строками; в прежних отчётах "
                 "для v26 указывалось 9/12 по более мягкой версии оценщика.")
    lines.append("")
    lines.append("| модель | строгая | points | pseudo | проба | A | B | C | D | пересказ |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")

    table = []
    for label, sp, pp in ROWS:
        s = strict_row(os.path.join(EV, sp))
        p = probe_row(os.path.join(EV, pp))
        if s is None:
            st = "нет замера"
            pts = "—"
            pse = "—"
        else:
            st = "%s/%s" % (fmt(s["pass"]), s["n"])
            pts = "%+d" % s["points"] if isinstance(s["points"], int) else "—"
            pse = fmt(s["pseudo"])
        if p is None:
            pr = "нет замера"
            cls = {"A": "—", "B": "—", "C": "—", "D": "—"}
            echo = "—"
        elif "raw" in p:
            pr = "не разобрано"
            cls = {"A": "—", "B": "—", "C": "—", "D": "—"}
            echo = "—"
        else:
            pr = "%s/%s" % (p["pass"], p["n"])
            cls = p.get("classes", {})
            echo = p.get("echo", "—")
        row = "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            label, st, pts, pse, pr, cls.get("A", "—"), cls.get("B", "—"),
            cls.get("C", "—"), cls.get("D", "—"), echo)
        lines.append(row)
        table.append((label, st, pts, pr))

    lines.append("")
    missing = [r[0] for r in table if r[1] == "нет замера" or r[3] == "нет замера"]
    if missing:
        lines.append("Не готовы замеры: " + ", ".join(missing) + ".")
    else:
        lines.append("Все замеры собраны.")

    md = "\n".join(lines) + "\n"
    open(a.out, "w", encoding="utf-8").write(md)
    print(md)
    print("saved:", a.out)


if __name__ == "__main__":
    main()
