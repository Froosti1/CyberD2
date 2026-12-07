#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Почему харвест отклоняет сессии: причина по каждой.

Ночной сборщик пишет только «rejected=8», не говоря почему. Здесь критерии
чистоты из build_corpus_v32.build_trajectory проверяются по одному и
выводится первая невыполненная. Это превращает «89% отклонено» в список
устранимых причин.

Критерии (в порядке проверки в сборщике):
  1. есть текст миссии длиннее 100 символов;
  2. шагов с завершёнными вызовами >= 3;
  3. каждый bash имеет непустой description;
  4. ни одна команда не повторяется больше двух раз;
  5. в выводе нет req_ id, которых нет в таблице request;
  6. минимум две пары code=NNN и две size=N;
  7. есть завершающий текст (иначе подставляется заглушка).
"""
import json
import re
import sqlite3
import sys
from collections import Counter

sys.path.insert(0, "/root")
import build_corpus_v32 as b32  # noqa: E402

DB = b32.DB
REQ = re.compile(r"req_[A-Za-z0-9]+")


def reason(con, sid, schemas):
    rows = con.execute("select json_extract(data,'$.type'), data from part "
                       "where session_id=? order by time_created", (sid,)).fetchall()
    parts = []
    for ptype, raw in rows:
        try:
            parts.append((ptype, json.loads(raw)))
        except Exception:      # noqa: BLE001
            continue

    mission = ""
    for ptype, data in parts:
        if ptype == "text":
            t = (data.get("text") or "").strip()
            if t and len(t) > 100 and not mission:
                mission = t
    if not mission:
        return "1: нет текста миссии (>100 симв.)"

    stored = {r[0] for r in con.execute("select id from request where session_id=?", (sid,))}
    steps, cmds, blob, baddesc = 0, [], [], 0
    for ptype, data in parts:
        if ptype != "tool":
            continue
        state = data.get("state") or {}
        name = data.get("tool")
        args = state.get("input") or {}
        out = str(state.get("output") or "")
        if state.get("status") != "completed" or name not in schemas:
            continue
        if name == "bash":
            cmd = str(args.get("command") or "")
            if not str(args.get("description") or "").strip():
                baddesc += 1
            cmds.append(" ".join(cmd.split()))
        steps += 1
        blob.append(out)

    if baddesc:
        return "3: bash без description (%d)" % baddesc
    if steps < 3:
        return "2: мало шагов (%d)" % steps
    if cmds:
        worst = max(cmds.count(c) for c in set(cmds))
        if worst > 2:
            top = Counter(cmds).most_common(1)[0]
            return "4: повтор команды %dx (%s)" % (worst, top[0][:40])
    ids = set(REQ.findall(" ".join(blob)))
    invented = ids - stored
    if invented:
        return "5: выдуман(ы) id %s" % ",".join(sorted(invented))[:60]
    joined = " ".join(blob)
    nc = len(re.findall(r"code=\d{3}", joined))
    ns = len(re.findall(r"size=\d+", joined))
    if nc < 2 or ns < 2:
        return "6: мало измерений (code=%d, size=%d)" % (nc, ns)
    return "OK — чистая"


def main():
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    schemas = b32.tool_schemas(b32.load_replay())
    sids = [r[0] for r in con.execute(
        "select session_id from part where json_extract(data,'$.type')='tool' "
        "group by session_id order by max(time_created) desc limit ?", (lim,))]
    print("проверяю последних сессий:", len(sids), "| известных инструментов:", len(schemas))
    cnt = Counter()
    print("\n%-32s %-46s %s" % ("сессия", "причина", "шагов"))
    for sid in sids:
        r = reason(con, sid, schemas)
        cnt[r.split(":")[0] if ":" in r else "OK"] += 1
        steps = con.execute("select count(*) from part where session_id=? and "
                            "json_extract(data,'$.type')='tool'", (sid,)).fetchone()[0]
        print("%-32s %-46s %d" % (sid[:32], r[:46], steps))
    print("\nсводка причин:")
    names = {"1": "нет миссии", "2": "мало шагов", "3": "bash без description",
             "4": "повтор команды", "5": "выдуманный id", "6": "мало измерений",
             "OK": "чистая"}
    for k, v in cnt.most_common():
        print("  %-24s %d" % (names.get(k, k), v))
    con.close()


if __name__ == "__main__":
    main()
