#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Экспорт истории находок и их проверок из базы CyberStrike.

Что выгружается:
  findings.json   — все записи таблицы vulnerability целиком, с расшифровкой
                    evidence_request_ids и признаком дубля;
  evidence.json   — каждый сохранённый запрос, на который ссылается находка:
                    метод, хост, путь, код ответа, размер, время;
  timeline.json   — хронология по каждой находке: когда создана, когда
                    обновлялась, какая сессия и модель её оформили,
                    сколько всего запросов в той сессии;
  coverage.json   — заметки о покрытии (что проверено, что нет);
  inspection.json — очередь проверок: цели, статус, приоритет;
  findings.csv    — плоская таблица для Excel.

Скрипт только читает базу. Ничего не меняет.
"""
import csv
import json
import os
import sqlite3
import sys

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
OUT = "/root/export"


def ts(ms):
    """миллисекунды epoch -> ISO UTC"""
    if not ms:
        return ""
    import datetime
    return datetime.datetime.utcfromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M:%S")


def json_list(v):
    if not v:
        return []
    try:
        d = json.loads(v)
        return d if isinstance(d, list) else [d]
    except Exception:
        return [x.strip() for x in str(v).split(",") if x.strip()]


def main():
    os.makedirs(OUT, exist_ok=True)
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    cols = [r[1] for r in cur.execute("PRAGMA table_info(vulnerability)")]
    rows = cur.execute("SELECT * FROM vulnerability ORDER BY time_created").fetchall()

    findings, all_req_ids = [], set()
    for r in rows:
        d = {c: r[c] for c in cols}
        d["created_utc"] = ts(d.get("time_created"))
        d["updated_utc"] = ts(d.get("time_updated"))
        d["evidence_ids"] = json_list(d.get("evidence_request_ids"))
        d["is_duplicate"] = bool(d.get("duplicate_of"))
        all_req_ids.update(d["evidence_ids"])

        # сессия и модель, оформившие находку
        s = cur.execute(
            "SELECT id, title, time_created FROM session WHERE id=?",
            (d["session_id"],)).fetchone()
        d["session_title"] = s["title"] if s else ""
        d["session_created_utc"] = ts(s["time_created"]) if s else ""
        m = cur.execute(
            "SELECT json_extract(data,'$.modelID') AS model, "
            "       json_extract(data,'$.providerID') AS prov "
            "FROM message WHERE session_id=? AND json_extract(data,'$.role')='assistant' "
            "ORDER BY time_created LIMIT 1", (d["session_id"],)).fetchone()
        d["model"] = (m["model"] if m else "") or ""
        d["provider"] = (m["prov"] if m else "") or ""
        d["session_request_count"] = cur.execute(
            "SELECT COUNT(*) FROM request WHERE session_id=?",
            (d["session_id"],)).fetchone()[0]
        findings.append(d)

    # улики
    evidence = []
    for rid in sorted(all_req_ids):
        q = cur.execute(
            "SELECT id, session_id, method, host, port, canonical_path, "
            "       normalized_path, scheme, response_status, response_size, "
            "       response_content_type, operation, time_created "
            "FROM request WHERE id=?", (rid,)).fetchone()
        if not q:
            evidence.append({"request_id": rid, "found": False})
            continue
        e = dict(q)
        e["request_id"] = rid
        e["found"] = True
        e["created_utc"] = ts(q["time_created"])
        e["url"] = "%s://%s%s%s" % (q["scheme"] or "https", q["host"] or "",
                                    ":" + str(q["port"]) if q["port"] and
                                    q["port"] not in (80, 443) else "",
                                    q["canonical_path"] or q["normalized_path"] or "")
        e["used_by"] = [f["id"] for f in findings if rid in f["evidence_ids"]]
        # сырой запрос обрезаем: интересует строка запроса, а не тело
        raw = cur.execute("SELECT raw_request FROM request WHERE id=?", (rid,)).fetchone()
        e["raw_request_head"] = (raw[0] or "").split("\n")[0][:300] if raw else ""
        evidence.append(e)

    # покрытие и очередь проверок
    coverage = [dict(r) for r in cur.execute(
        "SELECT asset, class, scope, note, tested_by, request_id, time_created "
        "FROM coverage_note ORDER BY time_created")]
    for c in coverage:
        c["created_utc"] = ts(c["time_created"])

    inspection = [dict(r) for r in cur.execute(
        "SELECT domain, target_key, target_label, status, priority, "
        "       substr(coalesce(evidence,''),1,300) AS evidence, time_created "
        "FROM inspection_queue ORDER BY time_created")]
    for i in inspection:
        i["created_utc"] = ts(i["time_created"])

    # хронология: все находки + проверки по времени
    timeline = []
    for f in findings:
        timeline.append({"time_utc": f["created_utc"], "kind": "находка",
                         "id": f["id"], "what": "%s [%s]" % (f["title"], f["severity"]),
                         "session": f["session_id"], "model": f["model"]})
        if f["updated_utc"] and f["updated_utc"] != f["created_utc"]:
            timeline.append({"time_utc": f["updated_utc"], "kind": "обновление",
                             "id": f["id"], "what": f["title"],
                             "session": f["session_id"], "model": f["model"]})
    timeline.sort(key=lambda x: x["time_utc"])

    def dump(name, obj):
        p = os.path.join(OUT, name)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=1, default=str)
        print("  %-18s %7d Б  %d записей" % (name, os.path.getsize(p),
                                             len(obj) if isinstance(obj, list) else 1))

    print("=== выгрузка ===")
    dump("findings.json", findings)
    dump("evidence.json", evidence)
    dump("coverage.json", coverage)
    dump("inspection.json", inspection)
    dump("timeline.json", timeline)

    # плоский CSV
    csvp = os.path.join(OUT, "findings.csv")
    with open(csvp, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["id", "дата UTC", "критичность", "CWE", "статус", "дубль",
                    "заголовок", "эндпоинт", "модель", "улик", "id улик",
                    "сессия", "описание"])
        for f in findings:
            w.writerow([f["id"], f["created_utc"], f["severity"], f["cwe_id"] or "",
                        f["status"], f["duplicate_of"] or "", f["title"],
                        f.get("endpoint") or "", f["model"], len(f["evidence_ids"]),
                        ",".join(f["evidence_ids"]), f["session_id"],
                        (f["description"] or "")[:300]])
    print("  findings.csv       %7d Б" % os.path.getsize(csvp))

    # краткая сводка в консоль
    print("\n=== сводка ===")
    print("всего находок:", len(findings))
    by_sev = {}
    for f in findings:
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1
    print("по критичности:", by_sev)
    print("дублей:", sum(1 for f in findings if f["is_duplicate"]))
    print("улик найдено:", sum(1 for e in evidence if e["found"]), "из", len(evidence))
    print("покрытие:", len(coverage), "| очередь проверок:", len(inspection))


if __name__ == "__main__":
    sys.exit(main())
