#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Прямой подсчёт повторов bash-команд по сессиям миссий.

Не доверяем одному полю repeat_max из оценки миссии: считаем по базе, сколько
раз каждая команда встречалась внутри сессии, и берём максимум. Так видно,
был ли реальный повтор 4+ раз, а не только штраф по порогу 3.
"""
import collections
import json
import re
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
TSV = "/root/stage11_batch/summary.tsv"
DRV = "/root/stage11_batch/driver.log"
CUT = "07:03:31"          # перезапуск шима с машинным маркером


def norm(cmd):
    """Нормализация: без хвостовых пробелов, схлопнутые пробелы."""
    return re.sub(r"\s+", " ", (cmd or "").strip())


def sessions():
    out = []
    for line in open(TSV, encoding="utf-8").read().splitlines()[1:]:
        p = line.split("\t")
        if len(p) >= 7:
            out.append({"tag": p[0], "sid": p[1], "repeat": p[6]})
    return out


START_RE = re.compile(r"===\s+(\S+)\s+START\s+(\d\d:\d\d:\d\d)\s+===")


def starts():
    """Метки старта миссий из драйвера. Строки вида '=== s11m1 START 05:52:53 ==='."""
    d = {}
    for line in open(DRV, encoding="utf-8", errors="replace"):
        m = START_RE.search(line)
        if m:
            d[m.group(1)] = m.group(2)
    return d


def main():
    con = sqlite3.connect(DB)
    st = starts()
    rows = []
    for s in sessions():
        sid = s["sid"]
        cmds = []
        for (data,) in con.execute(
                "select data from part where session_id=? "
                "and json_extract(data,'$.type')='tool' "
                "and json_extract(data,'$.tool')='bash' order by time_created",
                (sid,)):
            try:
                obj = json.loads(data)
            except (TypeError, ValueError):
                continue
            cmd = ((obj.get("state") or {}).get("input") or {}).get("command")
            if cmd:
                cmds.append(norm(cmd))
        cnt = collections.Counter(cmds)
        top = cnt.most_common(1)[0] if cnt else ("", 0)
        rows.append({
            "tag": s["tag"], "sid": sid, "start": st.get(s["tag"], "—"),
            "group": "before" if st.get(s["tag"], "99:99:99") < CUT else "after",
            "repeat_score": s["repeat"], "bash": len(cmds),
            "max_repeat": top[1], "worst": top[0][:80],
        })

    print("%-8s %-8s %-7s %-7s %-7s %s" % (
        "tag", "старт", "группа", "repeat", "макс.повтор", "самая частая команда"))
    for r in rows:
        print("%-8s %-8s %-7s %-7s %-7d %s" % (
            r["tag"], r["start"], r["group"], r["repeat_score"],
            r["max_repeat"], r["worst"]))

    print()
    for g in ("before", "after"):
        sub = [r for r in rows if r["group"] == g]
        if not sub:
            continue
        hi = [r for r in sub if r["max_repeat"] >= 4]
        print("%-6s миссий=%d, с реальным повтором >=4: %d/%d (%s)" % (
            g, len(sub), len(hi), len(sub),
            ("%.0f%%" % (100.0 * len(hi) / len(sub))) if sub else "—"))
        for r in hi:
            print("        %s: %d x «%s»" % (r["tag"], r["max_repeat"], r["worst"]))


if __name__ == "__main__":
    main()
