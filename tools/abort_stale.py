#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""abort_stale.py — останавливает незавершённые сессии панели перед миссией.

Зачем. `prompt_async` живёт в панели дольше, чем раннер: после таймаута
`run_one.sh` модель старой сессии продолжает вызывать bash. Обёртка улик и
шим берут сессию из /tmp/cs_evid_session, поэтому запросы старой сессии
приписываются НОВОЙ миссии: в её таблицу падают чужие улики (t72 → lab_easy:
7 записей DVWA), а шим по ним дописывает находки. Замер после этого невалиден.

Скрипт находит сессии, у которых последнее сообщение assistant не имеет
time.completed, и посылает POST /session/<id>/abort.

    abort_stale.py [--keep <session_id>] [--dry]
"""
import json
import sqlite3
import sys
import urllib.request

BASE = "http://127.0.0.1:4096"
DB = "/root/.local/share/cyberstrike/cyberstrike.db"


def post(path):
    req = urllib.request.Request(BASE + path, data=b"{}",
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status
    except Exception as exc:  # noqa: BLE001
        return "ERR:%s" % exc


def main():
    keep = ""
    dry = "--dry" in sys.argv
    if "--keep" in sys.argv:
        keep = sys.argv[sys.argv.index("--keep") + 1]
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=5)
    try:
        rows = con.execute(
            "select s.id, coalesce(s.title,''),"
            " (select json_extract(m.data,'$.time.completed') from message m"
            "  where m.session_id=s.id and json_extract(m.data,'$.role')='assistant'"
            "  order by m.time_created desc limit 1)"
            " from session s order by s.time_created desc limit 12").fetchall()
    finally:
        con.close()
    stale = [r[0] for r in rows if r[0] != keep and r[2] in (None, "", "null")]
    out = {"checked": len(rows), "stale": stale, "aborted": {}}
    if dry:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    for sid in stale:
        out["aborted"][sid] = post("/session/%s/abort" % sid)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
