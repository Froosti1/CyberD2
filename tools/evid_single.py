#!/usr/bin/env python3
"""Single-request evidence ingest.

Для находок-конфигураций (TLS 1.0/1.1, отсутствующие заголовки, открытый путь)
дифференциальной пары нет: достаточно одного реального запроса. Скрипт делает
ровно один запрос, кладёт его в хранилище улик CyberStrike через /session/ingest
и печатает реальные id из таблицы request.

Usage:
    evid_single.py <session_id> <url>

Session id можно не передавать: берётся из /root/current_sid.txt.
"""
import json
import sqlite3
import sys
import urllib.request

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
API = "http://127.0.0.1:4096"


def fetch(url):
    from curl_cffi import requests as creq
    r = creq.get(url, impersonate="chrome", timeout=60, allow_redirects=True)
    return r.status_code, dict(r.headers), r.text


def build_raw(url, headers):
    from urllib.parse import urlsplit
    u = urlsplit(url)
    path = u.path + (("?" + u.query) if u.query else "")
    lines = [
        f"GET {path} HTTP/1.1",
        f"Host: {u.netloc}",
        f"User-Agent: {headers.get('user-agent', 'Mozilla/5.0')}",
        "Accept: */*",
        "Connection: close",
        "",
        "",
    ]
    return "\r\n".join(lines)


def ingest(sid, url, status, headers, body):
    payload = {
        "text": build_raw(url, headers),
        "scheme": "https",
        "sessionID": sid,
        "response": {"status": status, "headers": headers, "body": body},
    }
    req = urllib.request.Request(
        API + "/session/ingest",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status


def ingest_url(url, sid=None):
    """Один запрос + регистрация в хранилище улик. Возвращает словарь."""
    if sid is None:
        try:
            sid = open("/root/current_sid.txt").read().strip()
        except OSError:
            sid = None
    if not sid:
        return {"error": "EVID_NO_SESSION: /root/current_sid.txt пуст"}
    if not url.startswith(("http://", "https://")):
        return {"error": f"USAGE_ERROR: нужен один URL, получено {url!r}"}
    try:
        status, headers, body = fetch(url)
    except Exception as exc:  # noqa: BLE001
        return {"error": f"FETCH_FAILED: {exc}"}
    http_status = ingest(sid, url, status, headers, body)
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = con.execute(
        "select id, method, host, response_status, response_size "
        "from request where session_id=? order by time_created desc limit 3",
        (sid,),
    ).fetchall()
    return {
        "session": sid,
        "url": url,
        "status": status,
        "bytes": len(body.encode()),
        "ingest_http": http_status,
        "ids": [r[0] for r in rows],
        "requests": rows,
        "security_headers_present": sorted(
            h for h in headers
            if h.lower() in {
                "strict-transport-security", "content-security-policy",
                "x-frame-options", "x-content-type-options",
                "referrer-policy", "permissions-policy",
            }
        ),
    }


def main():
    args = sys.argv[1:]
    sid = None
    if len(args) >= 2 and args[0].startswith("ses_"):
        sid, url = args[0], args[1]
    elif args:
        url = args[0]
        try:
            sid = open("/root/current_sid.txt").read().strip()
        except OSError:
            sid = None
    else:
        print("usage: evid_single.py [session_id] <url>")
        return 1

    if not sid:
        print("EVID_NO_SESSION: /root/current_sid.txt пуст, улики не собраны")
        return 3
    if not url.startswith(("http://", "https://")):
        print(f"USAGE_ERROR: нужен один URL, получено {url!r}")
        return 2

    try:
        status, headers, body = fetch(url)
    except Exception as exc:  # noqa: BLE001
        print(f"FETCH_FAILED: {exc}")
        return 2

    http_status = ingest(sid, url, status, headers, body)

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = con.execute(
        "select id, method, host, response_status, response_size "
        "from request where session_id=? order by time_created desc limit 3",
        (sid,),
    ).fetchall()
    ids = [r[0] for r in rows]

    print(json.dumps({
        "session": sid,
        "url": url,
        "status": status,
        "bytes": len(body.encode()),
        "ingest_http": http_status,
        "ids": ids,
        "requests": rows,
        "security_headers_present": sorted(
            h for h in headers
            if h.lower() in {
                "strict-transport-security", "content-security-policy",
                "x-frame-options", "x-content-type-options",
                "referrer-policy", "permissions-policy",
            }
        ),
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
