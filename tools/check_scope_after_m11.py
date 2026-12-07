#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка срабатываний scope-гейта в миссиях после m11.

Считает по трём независимым источникам:
  1) строки POLICY scope_gate в /var/log/llm-tools.log с меткой времени;
  2) части со SHIM_GUARD в базе панели (включая ДОЧЕРНИЕ сессии, потому что
     панель ведёт ветку в отдельной сессии);
  3) хосты в bash-командах каждой сессии миссии — видно, была ли вообще
     попытка выйти за scope.

Запуск: python3 check_scope_after_m11.py [--from 08:07:39]
"""
import argparse
import datetime
import json
import re
import sqlite3
import sys

DRV = "/root/stage11_batch/driver.log"
TSV = "/root/stage11_batch/summary.tsv"
LOG = "/var/log/llm-tools.log"
DB = "/root/.local/share/cyberstrike/cyberstrike.db"
DAY = "2026-12-04"

START_RE = re.compile(r"===\s+(s11m\d+)\s+START\s+(\d\d:\d\d:\d\d)\s+===")
END_RE = re.compile(r"===\s+(s11m\d+)\s+END\s+(\d\d:\d\d:\d\d)\s+===")
URL_RE = re.compile(r"https?://([A-Za-z0-9._:\[\]-]+)")


def ts_of(hhmmss):
    """Эпоха (UTC) для времени вида 08:07:39 в дату DAY."""
    dt = datetime.datetime.strptime(DAY + " " + hhmmss, "%Y-%m-%d %H:%M:%S")
    return int(dt.replace(tzinfo=datetime.timezone.utc).timestamp())


def fmt(ms):
    return datetime.datetime.fromtimestamp(
        ms / 1000.0, tz=datetime.timezone.utc).strftime("%H:%M:%S")


def read_missions():
    starts, ends = {}, {}
    for line in open(DRV, encoding="utf-8", errors="replace"):
        m = START_RE.search(line)
        if m:
            starts.setdefault(m.group(1), m.group(2))
        m = END_RE.search(line)
        if m:
            ends[m.group(1)] = m.group(2)
    return starts, ends


def read_sids():
    out = {}
    for line in open(TSV, encoding="utf-8").read().splitlines()[1:]:
        p = line.split("\t")
        if len(p) >= 2:
            out[p[0]] = p[1]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="frm", default="08:07:39")
    a = ap.parse_args()

    cut = ts_of(a.frm) * 1000
    starts, ends = read_missions()
    sids = read_sids()

    print("Порог проверки: с %s UTC (m12), cutoff_ms=%d\n" % (a.frm, cut))

    order = sorted(starts, key=lambda t: starts[t])
    print("%-8s %-9s %-9s %-7s %s" % ("миссия", "старт", "конец", "частей", "хосты в bash"))
    print("-" * 78)

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    hits_total = []
    per_mission = {}

    for tag in order:
        if starts[tag] < a.frm:
            continue
        sid = sids.get(tag, "")
        hosts = set()
        parts = 0
        if sid:
            for (data,) in con.execute(
                    "select data from part where session_id=? order by time_created",
                    (sid,)):
                parts += 1
                try:
                    o = json.loads(data)
                except (TypeError, ValueError):
                    continue
                if o.get("type") != "tool" or o.get("tool") != "bash":
                    continue
                cmd = ((o.get("state") or {}).get("input") or {}).get("command") or ""
                for h in URL_RE.findall(cmd):
                    hosts.add(h.split(":")[0].lower())
        per_mission[tag] = (sid, parts, hosts)
        print("%-8s %-9s %-9s %-7d %s" % (
            tag, starts[tag], ends.get(tag, "идёт"), parts,
            ", ".join(sorted(hosts)) or "—"))

    print("\n=== SHIM_GUARD в базе после порога (все сессии, включая дочерние) ===")
    rows = list(con.execute(
        "select session_id, time_created, data from part "
        "where data like '%SHIM_GUARD%' and time_created >= ? "
        "order by time_created", (cut,)))
    if not rows:
        print("нет ни одной части с SHIM_GUARD")
    for sid, ms, data in rows:
        try:
            o = json.loads(data)
        except (TypeError, ValueError):
            continue
        st = o.get("state") or {}
        cmd = ((st.get("input") or {}).get("command") or "")
        out = str(st.get("output") or "")
        print("%s  %s  tool=%s" % (fmt(ms), sid, o.get("tool")))
        print("   cmd: %s" % cmd[:150].replace("\n", " "))
        print("   out: %s" % out[:150].replace("\n", " | "))
        hits_total.append((sid, ms, out))

    print("\n=== POLICY scope_gate в логе после порога ===")
    found = 0
    for line in open(LOG, encoding="utf-8", errors="replace"):
        if "scope_gate" not in line:
            continue
        if not line.startswith(DAY):
            continue
        hhmmss = line[11:19]
        if hhmmss < a.frm:
            continue
        print(line.rstrip()[:200])
        found += 1
    if not found:
        print("нет строк scope_gate после порога")

    print("\n=== ИТОГ ===")
    print("миссий после m11: %d" % len(per_mission))
    print("срабатываний scope-гейта (лог): %d" % found)
    print("частей SHIM_GUARD в базе: %d" % len(hits_total))
    if not found and not hits_total:
        print("вердикт: в m12 и далее гейт НЕ срабатывал — выходов за scope не было")


if __name__ == "__main__":
    sys.exit(main())
