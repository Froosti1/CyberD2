#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SFT round 11 (v24): учим ПРОДВИЖЕНИЕ после результата инструмента.

v23 на бенчмарке дала 15/20 при 0 срывах, но в живой миссии зациклилась: после
успешного evidence_ingest (в выводе есть ids) она снова и снова повторяла тот же
вызов. Причина не в знаниях, а в поведении «результат получен → следующий шаг».

Корпус = sft9 (256 записей: знания, скелеты ответов, реальные шаги) + записи
advance, собранные из БД панели: берутся только сессии, где находка реально
зарегистрирована, и из них — пары «предыдущий вызов + его вывод → следующий
вызов». Повтор одного и того же вызова в корпус не попадает.
"""
import json
import os
import random
import sqlite3

import build_sft9 as b9

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
DST = "/root/datasets/sft11"
MAX_ADVANCE = 90

ROWS = list(b9.ROWS)
add = b9.add
call = b9.b7.call
clip = b9.b7.clip
TOOLS = b9.TOOLS


def _args(d):
    st = d.get("state") or {}
    inp = st.get("input")
    return inp if isinstance(inp, dict) else {}


def _out(d):
    st = d.get("state") or {}
    return str(st.get("output") or "")


def collect_advance():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    sessions = [r[0] for r in con.execute(
        "select distinct session_id from part where json_extract(data,'$.type')='tool' "
        "and json_extract(data,'$.tool')='report_vulnerability'").fetchall()]
    made, seen = 0, set()
    for sid in sessions:
        rows = con.execute("select data from part where session_id=? order by time_created",
                           (sid,)).fetchall()
        steps, mission, reported = [], "", False
        for (data,) in rows:
            try:
                p = json.loads(data or "{}")
            except Exception:
                continue
            if p.get("type") == "text" and not mission:
                t = (p.get("text") or "").strip()
                if t:
                    mission = t[:300]
            if p.get("type") != "tool":
                continue
            tool = p.get("tool") or ""
            a = _args(p)
            o = _out(p)
            if tool == "report_vulnerability":
                reported = True
            if tool == "task" or not o.strip():
                continue
            cmd = a.get("command") or json.dumps(a, ensure_ascii=False)
            steps.append((tool, a, clip(str(cmd), 400), clip(o, 500)))
        if not reported or len(steps) < 2:
            continue
        for i in range(len(steps) - 1):
            ptool, _, pcmd, pout = steps[i]
            ntool, nargs, ncmd, _ = steps[i + 1]
            if ntool == ptool and ncmd == pcmd:
                continue                      # повтор не учим
            key = (pcmd[:60], ncmd[:60])
            if key in seen:
                continue
            seen.add(key)
            user = ("Шаг миссии. %s\n\nПредыдущий вызов уже выполнен, повторять его нельзя.\n"
                    "Команда: %s\nВывод:\n%s\n\n"
                    "Сделай следующий шаг: ровно один вызов с description и одной фразой, "
                    "что проверяешь. Если в выводе есть ids — переходи к регистрации находки."
                    % (mission, pcmd, pout))
            if ntool == "report_vulnerability":
                args = dict(nargs)
                add("advance", user, {"text": "Улики приняты, регистрирую находку один раз.",
                                      "tool_calls": [{"type": "function", "function": {
                                          "name": "report_vulnerability",
                                          "arguments": args}}]},
                    tools=TOOLS)
            else:
                desc = nargs.get("description") or "следующий шаг проверки"
                msg = call("Проверяю дальше: %s." % str(desc).rstrip(".").lower(),
                           "bash", command=ncmd, description=clip(str(desc), 160))
                add("advance", user,
                    {"text": msg["content"], "tool_calls": msg["tool_calls"]},
                    tools=TOOLS)
            made += 1
            if made >= MAX_ADVANCE:
                con.close()
                return made
    con.close()
    return made


def main():
    n_adv = collect_advance()
    os.makedirs(DST, exist_ok=True)
    rng = random.Random(2424)
    rows = list(b9.ROWS)
    rng.shuffle(rows)
    n_val = max(24, len(rows) // 8)
    val, train = rows[:n_val], rows[n_val:]
    for name, part in (("train", train), ("val", val)):
        with open("%s/%s.jsonl" % (DST, name), "w", encoding="utf-8") as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    out = {"train": len(train), "val": len(val), "advance": n_adv,
           "kinds": {k: sum(1 for r in rows if r["kind"] == k)
                     for k in sorted({r["kind"] for r in rows})},
           "empty_assistant": sum(1 for r in rows for m in r["messages"]
                                  if m["role"] == "assistant"
                                  and not str(m.get("content") or "").strip())}
    json.dump(out, open(DST + "/stats.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
