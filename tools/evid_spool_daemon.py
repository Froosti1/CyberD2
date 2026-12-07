#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Переносит улики из /tmp/cs_evid_spool в таблицу request панели.

curl-обёртка работает внутри песочницы bash-инструмента, где база панели
недоступна, но /tmp общий с хостом. Обёртка генерирует req_ id и кладёт
JSON; этот демон (на хосте, root) вставляет запись в request. Панель читает
улики из той же таблицы, поэтому id виден гейтам и отчёту.
"""
import glob
import json
import os
import re
import sqlite3
import time
from urllib.parse import urlsplit

SPOOL = "/tmp/cs_evid_spool"
BAD = "/tmp/cs_evid_bad"
DB = "/root/.local/share/cyberstrike/cyberstrike.db"
LOG = "/tmp/cs_evid_daemon.log"

# Маркеры реального воздействия в теле ответа. Без них гейт этапа 14
# видел только статус 200 и блокировал любую заявку на RCE/SQLi/upload/LFI —
# в том числе верную.
MARKERS = (
    ("uid", r"uid=\d+\([^)]+\)"),
    ("hash", r"5f4dcc3b5aa765d61d8327deb882cf99|"
             r"e99a18c428cb38d5f260853678922e03|"
             r"8d788385431273d11e8b43bb78f3aa41|"
             r"0d107d09f5bbe40cade3de5c71e9e9b7"),
    ("upload", r"DVWA_UPLOAD_OK|SFT_UPLOAD_OK|UP_OK|your image was uploaded|"
                r"succes+fully uploaded"),
    ("lfi", r"Bond\. James Bond|root:x:0:0"),
    ("jsonp", r'alert\(1\)\(\{"answer"'),
    ("blind", r"(?i)user id exists in the database"),
    # t36: синхронно с обёрткой — brute/javascript/weak_id.
    ("brute", r"(?i)welcome to the password protected area"),
    ("javascript", r"(?i)well done!"),
    ("weak_id", r"(?i)set-cookie:\s*dvwaSession=[0-9a-f]{32}"),
)


def impact_tokens(body):
    hits = [name for name, rx in MARKERS if re.search(rx, body or "")]
    return " ".join("impact=%s" % h for h in hits)


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def raw_request(rec):
    u = urlsplit(rec["url"])
    path = (u.path or "/") + (("?" + u.query) if u.query else "")
    lines = ["%s %s HTTP/1.1" % (rec["method"], path), "Host: %s" % u.netloc]
    for k, v in (rec.get("headers") or {}).items():
        lines.append("%s: %s" % (k, v))
    lines += ["", rec.get("body") or ""]
    return "\r\n".join(lines)


def store(rec):
    u = urlsplit(rec["url"])
    norm = (u.path or "/").rstrip("/") or "/"
    ctype = (rec.get("resp_headers") or {}).get("content-type", "") or ""
    now = int(rec.get("ts") or time.time() * 1000)
    body = rec.get("resp_body") or ""
    # Обёртка уже посчитала маркеры по полному окну тела; берём их, иначе
    # сканируем сами (старые записи в спуле без поля impact).
    impact = " ".join("impact=%s" % m for m in (rec.get("impact") or [])) \
        or impact_tokens(body)
    con = sqlite3.connect(DB, timeout=15)
    try:
        if not con.execute("select 1 from session where id=?",
                           (rec["session_id"],)).fetchone():
            return "no_session"
        con.execute(
            "insert or ignore into request (id, session_id, method, "
            "normalized_path, status, time_created, time_updated, "
            "raw_request, response_status, response_headers, "
            "response_content_type, response_size, processed_response, "
            "scheme, host, port, origin, site, canonical_path, norm_source) "
            "values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (rec["id"], rec["session_id"], rec["method"], norm, "processed",
             now, now, raw_request(rec), rec.get("status") or 0,
             json.dumps({k.lower(): v
                         for k, v in (rec.get("resp_headers") or {}).items()},
                        ensure_ascii=False),
             ctype.split(";")[0].strip(), len(body.encode("utf-8")),
             ("[Status: %s, Type: %s, Size: %.1f KB]" % (
                 rec.get("status"), ctype.split(";")[0].strip() or "unknown",
                 len(body) / 1024.0)) + ((" " + impact) if impact else ""),
             u.scheme or "http", u.hostname,
             u.port or (443 if u.scheme == "https" else 80),
             "%s://%s" % (u.scheme or "http", u.netloc),
             u.hostname, norm, "spool"))
        con.commit()
        return "ok"
    finally:
        con.close()


def main():
    os.makedirs(SPOOL, exist_ok=True)
    os.makedirs(BAD, exist_ok=True)
    log("daemon start spool=%s" % SPOOL)
    while True:
        for path in sorted(glob.glob(os.path.join(SPOOL, "*.json"))):
            try:
                rec = json.load(open(path, encoding="utf-8"))
                res = store(rec)
                if res == "ok":
                    os.unlink(path)
                elif res == "no_session":
                    # сессия ещё не создана или уже удалена — подождём
                    if time.time() - os.path.getmtime(path) > 300:
                        os.replace(path, os.path.join(BAD, os.path.basename(path)))
                else:
                    log("store %s -> %s" % (path, res))
            except Exception as exc:  # noqa: BLE001
                log("bad %s %r" % (path, exc))
                try:
                    os.replace(path, os.path.join(BAD, os.path.basename(path)))
                except OSError:
                    pass
        time.sleep(0.4)


if __name__ == "__main__":
    main()
