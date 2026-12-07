#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Печатает реальные evidence id (req_...) текущей сессии.

Зачем: когда модель пытается зарегистрировать находку с выдуманным id,
гейт шима заменяет регистрацию на этот скрипт. Скрипт показывает, какие
id действительно есть, — и модель регистрирует с настоящим либо сначала
собирает улики.

Источник истины — хранилище CyberStrike: id попадают туда, когда evid.sh
(evidence_ingest.py) отправляет запросы на /session/ingest. Ищем только
в bash-частях: там лежит вывод инструмента. Части report_vulnerability
намеренно не читаем, иначе выдуманный id подтвердил бы сам себя.

Использование:
    evidence_ids.py [session_id]      # без аргумента берёт /root/current_sid.txt
"""
import json
import re
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
SID_FILE = "/root/current_sid.txt"
ID_RE = re.compile(r"req_[A-Za-z0-9]{8,}")


def session_id():
    if len(sys.argv) > 1 and sys.argv[1].strip():
        return sys.argv[1].strip()
    try:
        return open(SID_FILE, encoding="utf-8").read().strip()
    except OSError:
        return ""


def main():
    sid = session_id()
    if not sid:
        print("NO_SESSION: session id не передан и /root/current_sid.txt пуст")
        return 2

    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    rows = con.execute(
        "select data from part where session_id=?"
        " and json_extract(data,'$.type')='tool'"
        " and json_extract(data,'$.tool')='bash'", (sid,)
    ).fetchall()

    ids = []
    for (raw,) in rows:
        for m in ID_RE.findall(raw or ""):
            if m not in ids:
                ids.append(m)

    print(json.dumps({"session": sid, "bash_parts": len(rows),
                      "ids": ids}, ensure_ascii=False, indent=1))
    if not ids:
        print("EVIDENCE_IDS: 0 — в этой сессии улик нет.")
        print("Сначала выполни:")
        print("  /root/evid.sh '<baseline_url>' '<exploit_url>' [marker]")
        print("Потом регистрируй с id из поля ids.")
        return 0

    print("EVIDENCE_IDS: %d — используй только эти id:" % len(ids))
    for i in ids:
        print("  " + i)
    return 0


if __name__ == "__main__":
    sys.exit(main())
