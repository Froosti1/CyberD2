#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Контроль загрязнения корпусов — рабочая версия.

Почему понадобилась замена. Штатный /root/check_contamination.py падает:
он читает вопросы прибора из JSON-файла как список словарей, а на деле
получает список строк, и умирает на `task.get("prompt")` с AttributeError.
То есть обязательная проверка из правил проекта не выполнялась ни разу.

Здесь вопросы берутся напрямую из модуля прибора (bench_clean.TASKS), где
они лежат кортежами (category, id, prompt, use_tools, checks) — то есть из
первоисточника, а не из промежуточного JSON.

Сравнение — по символьным 8-граммам: эта метрика нашла настоящие дубли
в bench_brain (S1/S2 давали 1.00), тогда как пословный Jaccard завышает
на общей доменной лексике.

Порог проекта: 0.45. Всё, что выше, — кандидат на загрязнение и печатается.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, "/root")
from bench_clean import TASKS   # noqa: E402

CORPORA = sorted(glob.glob("/root/datasets/sft*")) + ["/root/datasets/harvest"]
THRESHOLD = 0.45


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"[^a-zа-я0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def grams(s, n=8):
    s = norm(s)
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def jac(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def bench_questions():
    """Первоисточник: TASKS = [(cat, id, prompt, use_tools, checks), ...]."""
    out = []
    for t in TASKS:
        tid, prompt = t[1], t[2]
        out.append((tid, str(prompt)))
    return out


def corpus_rows(paths):
    """(источник, текст user-сообщения) по всем корпусам и карантину."""
    out = []
    for p in paths:
        files = []
        if os.path.isdir(p):
            files = sorted(glob.glob(os.path.join(p, "*.jsonl")))
        for f in files:
            try:
                fh = open(f, encoding="utf-8")
            except OSError:
                continue
            with fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except Exception:          # noqa: BLE001
                        continue
                    for m in r.get("messages", []):
                        if m.get("role") == "user":
                            src = os.path.basename(os.path.dirname(f)) + "/" + os.path.basename(f)
                            out.append((src, str(m.get("content"))))
                            break
    return out


def main():
    bench = bench_questions()
    corp = corpus_rows(CORPORA)
    print("вопросов прибора: %d | user-сообщений в корпусах: %d"
          % (len(bench), len(corp)))
    if not bench:
        print("ОШИБКА: вопросы прибора не извлечены")
        return 1
    if not corp:
        print("ВНИМАНИЕ: корпуса не найдены — проверять нечего")
        return 1

    bg = [(tid, grams(q)) for tid, q in bench]
    worst = {tid: (0.0, "") for tid, _ in bench}
    hits = []
    for src, text in corp:
        g = grams(text)
        if not g:
            continue
        for tid, b in bg:
            j = jac(g, b)
            if j > worst[tid][0]:
                worst[tid] = (j, src)
            if j >= THRESHOLD:
                hits.append((j, tid, src, norm(text)[:110]))

    print("\nхудшие совпадения по каждой задаче прибора:")
    for tid, (j, src) in sorted(worst.items(), key=lambda kv: -kv[1][0]):
        flag = "  ЗАГРЯЗНЕНИЕ" if j >= THRESHOLD else ""
        print("  %-6s %.2f  %s%s" % (tid, j, src, flag))

    mx = max(v[0] for v in worst.values())
    print("\nмаксимум: %.2f (порог %.2f)" % (mx, THRESHOLD))
    if hits:
        print("\nпревышения:")
        for j, tid, src, t in sorted(hits, reverse=True)[:20]:
            print("  %.2f %-6s %-30s %s" % (j, tid, src, t))
        print("\nВЕРДИКТ: корпус содержит текст задачи прибора — обучение запрещено")
        return 2
    print("ВЕРДИКТ: дублей нет, порог не превышен")
    return 0


if __name__ == "__main__":
    sys.exit(main())
