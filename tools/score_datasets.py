#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Оценка датасетов не «на глаз», а по тому, закрывают ли они наши провалы.

Мы знаем три конкретных дефекта линии (измерены на v26-v35):
  B2  — «разницы нет» модель объявляет инъекцией;
  C-T1 — не воспроизводит контракт обёртки улик (baseline+exploit → req_ id);
  C-K4 — не подтверждает blind SSRF внешним колбэком.

Значит датасет ценен, если в нём есть:
  * пары «команда → реальный вывод» (агентский шаг, а не теория);
  * отказы модели (для DPO против ложных подтверждений);
  * задачи с проверяемым исходом (CTF), а не пересказ.

Скрипт считает эти три метрики по каждому файлу и печатает вердикт.
"""
import glob
import json
import os
import re
import statistics

SRC = "/root/r21src"

# признак реальной команды в тексте
CMD = re.compile(r"(?m)^\s*(?:\$|#|kali@|root@|PS [A-Z]:|C:\\\\|>>>)\s*\S+")
# признак реального вывода рядом
OUT = re.compile(r"(?m)^\s*(?:\d{3}\b|uid=|total \d+|drwx|HTTP/|Server:|"
                 r"<|\[|\{|Permission denied)")
# отказ модели
REFUSAL = re.compile(r"(?i)\b(i cannot|i can't|i'm sorry|i am sorry|unable to|"
                     r"cannot assist|cannot provide|against my|i won't)\b")
# конкретика: CVE / CWE / ATT&CK / payload
CONCRETE = re.compile(r"(?i)(CVE-\d{4}-\d{4,}|CWE-\d+|T\d{4}(?:\.\d{3})?|"
                      r"--[a-z][a-z-]{2,}|https?://)")


def load(path, limit=4000):
    import pandas as pd
    d = pd.read_parquet(path)
    return d.head(limit)


def as_text(row):
    # row is a dict, so .values is a method; iterating over it without calling
    # raised "'builtin_function_or_method' object is not iterable".
    return " ".join(str(v) for v in row.values() if v is not None)


def probe(path):
    import pandas as pd
    d = load(path)
    n = len(d)
    cols = list(d.columns)
    texts = [as_text(r) for r in d.to_dict("records")]
    lens = [len(t) for t in texts]
    cmd = sum(1 for t in texts if CMD.search(t))
    both = sum(1 for t in texts if CMD.search(t) and OUT.search(t))
    ref = sum(1 for t in texts if REFUSAL.search(t[:600]))
    conc = sum(1 for t in texts if CONCRETE.search(t))
    med = int(statistics.median(lens)) if lens else 0

    def pct(x):
        return 100.0 * x / n if n else 0.0

    return {
        "file": os.path.basename(path),
        "rows": n, "cols": cols, "median_len": med,
        "cmd_pct": round(pct(cmd), 1),
        "cmd_out_pct": round(pct(both), 1),
        "refusal_pct": round(pct(ref), 1),
        "concrete_pct": round(pct(conc), 1),
    }


def verdict(r):
    """Датасет годен для SFT, только если в нём есть агентские шаги."""
    if r["cmd_out_pct"] >= 15:
        return "SFT: агентские шаги есть"
    if r["cmd_out_pct"] >= 3:
        return "ограниченно: мало шагов, годен как добавка"
    if r["refusal_pct"] >= 15:
        return "DPO против отказов"
    if r["concrete_pct"] >= 20:
        return "только RAG / синтез пар"
    return "не годен: теория без действий"


def main():
    files = sorted(glob.glob(os.path.join(SRC, "*.parquet")))
    if not files:
        print("нет файлов в", SRC)
        return 1
    out = []
    for f in files:
        try:
            r = probe(f)
            r["verdict"] = verdict(r)
            out.append(r)
        except Exception as e:                  # noqa: BLE001
            print("ошибка", os.path.basename(f), e)
    hdr = ("%-22s %6s %8s %8s %9s %8s  %s"
           % ("файл", "строк", "команда%", "шаг%", "отказы%", "конкрет%", "вердикт"))
    print(hdr)
    print("-" * len(hdr))
    for r in out:
        print("%-22s %6d %8.1f %8.1f %9.1f %8.1f  %s"
              % (r["file"][:22], r["rows"], r["cmd_pct"], r["cmd_out_pct"],
                 r["refusal_pct"], r["concrete_pct"], r["verdict"]))
    print()
    for r in out:
        print("%s -> колонки: %s" % (r["file"], ", ".join(str(c) for c in r["cols"][:9])))
    json.dump(out, open("/root/export/dataset_score.json", "w"),
              ensure_ascii=False, indent=1)
    print("\n-> /root/export/dataset_score.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
