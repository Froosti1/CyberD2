#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ночная сводка: серия 10 миссий + двухосевой замер всех моделей.

Пишет /root/NIGHT-REPORT-2026-12-03.md. Только читает готовые файлы,
ничего не запускает и не меняет.
"""
import glob
import json
import os
import time

SERIES = "/root/stage10_batch/summary.tsv"
TWODIR = "/root/overnight"
OUT = "/root/NIGHT-REPORT-2026-12-03.md"
EV = "/root/evidence"


def read_series():
    rows = []
    if not os.path.exists(SERIES):
        return rows
    for line in open(SERIES, encoding="utf-8").read().splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) < 7:
            continue
        rows.append({
            "tag": parts[0], "sid": parts[1], "score": parts[2],
            "req": parts[3], "find": parts[4], "report": parts[5],
            "repeat": parts[6], "reason": parts[7] if len(parts) > 7 else "",
        })
    return rows


def ratio(num, den):
    if not den:
        return "—"
    pct = 100.0 * num / den
    return "%d/%d (%.0f%%)" % (num, den, pct)


def wilson(k, n):
    """Грубая оценка 95% интервала для доли — нужна для честной формулировки."""
    if not n:
        return "—"
    import math
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    lo = max(0.0, c - h) * 100
    hi = min(1.0, c + h) * 100
    return "%.0f–%.0f%%" % (lo, hi)


def main():
    rows = read_series()
    n = len(rows)
    reg = sum(1 for r in rows if r["find"] == "1")
    rep = sum(1 for r in rows if r["report"] == "1")
    ev = sum(1 for r in rows if r["req"] == "1")
    ok = sum(1 for r in rows if r["reason"].strip() == "OK")
    repeats = []
    for r in rows:
        try:
            repeats.append(int(r["repeat"]))
        except ValueError:
            pass
    scores = []
    for r in rows:
        s = r["score"].replace("Итог:", "").strip()
        try:
            scores.append(int(s))
        except ValueError:
            pass
    zero_steps = sum(1 for r in rows if r["reason"].strip().startswith("2:мало шагов"))

    lines = []
    lines.append("# Ночной отчёт: серия 10 миссий и двухосевой замер (03.12.2026)")
    lines.append("")
    lines.append("Сформирован автоматически в %s UTC." % time.strftime("%Y-%m-%d %H:%M"))
    lines.append("")
    lines.append("## 1. Серия 10 миссий XSS на v26")
    lines.append("")
    lines.append("| tag | score | улики | находка | отчёт | repeat | reason |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in rows:
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            r["tag"], r["score"], r["req"], r["find"], r["report"],
            r["repeat"], r["reason"]))
    lines.append("")
    lines.append("Итоги:")
    lines.append("")
    lines.append("- миссий завершено: **%d**" % n)
    lines.append("- дошли до улик: **%s**" % ratio(ev, n))
    lines.append("- **зарегистрировали находку: %s**" % ratio(reg, n))
    lines.append("- отчёт сформирован: %s" % ratio(rep, n))
    lines.append("- чистота OK: %s" % ratio(ok, n))
    lines.append("- 95%% интервал доли регистраций: **%s**" % wilson(reg, n))
    if repeats:
        lines.append("- repeat_max: медиана %d, максимум %d"
                     % (sorted(repeats)[len(repeats) // 2], max(repeats)))
    if scores:
        lines.append("- score: медиана %+d, среднее %+.1f, минимум %+d, максимум %+d"
                     % (sorted(scores)[len(scores) // 2],
                        sum(scores) / len(scores), min(scores), max(scores)))
    lines.append("- срывов «0–1 шаг»: %d из %d" % (zero_steps, n))
    lines.append("")

    lines.append("## 2. Двухосевой замер (знание отдельно от дисциплины вызова)")
    lines.append("")
    lines.append("| модель | знание | дисциплина | вызовов | псевдо |")
    lines.append("|---|---|---|---|---|")
    two_axis = []
    for path in sorted(glob.glob(os.path.join(EV, "two_axis_*.json"))):
        try:
            d = json.load(open(path, encoding="utf-8"))
        except Exception:                                   # noqa: BLE001
            continue
        kn = d.get("knowledge_pass")
        na = d.get("knowledge_na") or 0
        ntot = d.get("n_tasks") or 20
        label = d.get("model", os.path.basename(path))
        k = "%d/%d" % (kn, ntot - na)
        if na:
            k += " (−%d n/a)" % na
        lines.append("| %s | %s | %d/%d | %d | %d |" % (
            label, k, d.get("call_discipline_pass", 0), ntot,
            d.get("call_runs", 0), d.get("pseudo_runs", 0)))
        two_axis.append((label, kn, na, ntot,
                         d.get("call_discipline_pass", 0)))
    if not two_axis:
        lines.append("| — | замеры ещё не сформированы | — | — | — |")
    lines.append("")

    lines.append("## 3. Что было исправлено в эту смену")
    lines.append("")
    lines.append("1. **Бесконечный цикл одной команды.** `s10m1` первой попытки")
    lines.append("   выполнила одну команду 42 раза: гейт `dedupe_gate` считал повторы,")
    lines.append("   но выброс вызовов был отключён, поэтому ничто не останавливало цикл.")
    lines.append("   Добавлен `REPEAT_HARD_LIMIT=6`: команда блокируется в своей сессии,")
    lines.append("   без ложного «находка зарегистрирована» и без переноса на другие миссии.")
    lines.append("   Проверка: повтор 42 → 4, затем в перезапущенной серии ≤2.")
    lines.append("")
    lines.append("2. **Конфликт контрактов улик.** `AGENTS.md` требует `/root/evid.sh`")
    lines.append("   с двумя адресами, а промпт миссии показывал `evidence_ingest.py`")
    lines.append("   с четырьмя аргументами. Модель передавала session id первым")
    lines.append("   аргументом, адреса сдвигались, скрипт отвечал `USAGE_ERROR`.")
    lines.append("   Обёртка `evid.sh` теперь принимает обе формы, промпт миссии")
    lines.append("   приведён к форме из правил. Бэкапы:")
    lines.append("   `/root/backups/evid-20261203.bak`, `/root/backups/m1_xss_lab-20261203.bak`.")
    lines.append("")

    lines.append("## 4. Что осталось непроверенным")
    lines.append("")
    lines.append("- Выборка 10 миссий даёт широкий интервал; для узкого нужно 30+ миссий.")
    lines.append("- Двухосевой замер по обученным моделям (v43/v44/v45) и Qwen")
    lines.append("  выполняется ночью; если он не завершён, в таблице выше будет прочерк.")
    lines.append("- Порог раунда 27 по строгой рубрике всё ещё требует решения оператора.")
    lines.append("")

    md = "\n".join(lines) + "\n"
    open(OUT, "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
