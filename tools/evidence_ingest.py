#!/usr/bin/env python3
"""Fetch baseline + exploit with a real browser TLS fingerprint, register the
requests in the CyberStrike evidence store through /session/ingest (the same
endpoint the HackBrowser extension uses), and print the resulting request ids.

Usage:
    evidence_ingest.py <session_id> <baseline_url> <exploit_url> [marker]

Аргументы только позиционные. Если URL нет или вместо него передан флаг,
скрипт печатает USAGE_ERROR и не делает запросов: так модель видит, что
именно не так, вместо DNS-ошибки на строке "--baseline".
"""
import json
import sqlite3
import sys
import urllib.request
from urllib.parse import urlsplit

DB = "/root/.local/share/cyberstrike/cyberstrike.db"
API = "http://127.0.0.1:4096"


def fetch(url):
    from curl_cffi import requests as creq
    r = creq.get(url, impersonate="chrome", timeout=60, allow_redirects=True)
    return r.status_code, dict(r.headers), r.text


def build_raw(url, headers):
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


def _is_url(u):
    return isinstance(u, str) and u.startswith(("http://", "https://"))


def main():
    sid = sys.argv[1] if len(sys.argv) > 1 else None
    base_url = sys.argv[2] if len(sys.argv) > 2 else None
    exp_url = sys.argv[3] if len(sys.argv) > 3 else None
    marker = sys.argv[4] if len(sys.argv) > 4 else "onmouseover"
    if marker.startswith("-") and len(sys.argv) > 5:
        marker = sys.argv[5]
    if not sid or not _is_url(base_url) or not _is_url(exp_url):
        print("USAGE_ERROR: нужны два URL — baseline и exploit.")
        print("Получено: session=%r baseline=%r exploit=%r" % (sid, base_url, exp_url))
        print("Формат: evidence_ingest.py <session_id> <baseline_url> <exploit_url> [marker]")
        print("Аргументы только позиционные; флаги --baseline/--exploit не поддерживаются.")
        return 1

    out = {}
    fetched = {}
    for label, url in (("baseline", base_url), ("exploit", exp_url)):
        try:
            status, headers, body = fetch(url)
        except Exception as exc:  # noqa: BLE001
            print(f"FETCH_FAILED {label}: {exc}")
            return 2
        fetched[label] = (url, status, headers, body)
        out[label] = {
            "status": status,
            "bytes": len(body.encode()),
            "marker_count": body.count(marker),
        }

    # Гейт класса C: baseline должен быть стабилен между двумя запросами подряд.
    # Если код или размер расходятся, вердикт по такому baseline недостоверен,
    # и улика НЕ регистрируется — модель получает CONTRADICTION вместо id.
    try:
        st2, _hd2, bd2 = fetch(base_url)
    except Exception as exc:  # noqa: BLE001
        print(f"FETCH_FAILED baseline(2): {exc}")
        return 2
    size2 = len(bd2.encode())
    if (st2, size2) != (out["baseline"]["status"], out["baseline"]["bytes"]):
        print("CONTRADICTION: baseline нестабилен между двумя запросами подряд: "
              f"{out['baseline']['status']}/{out['baseline']['bytes']} Б vs {st2}/{size2} Б.")
        print("Улики не зарегистрированы. Перепроверь baseline (антикэш, другой id) "
              "и не регистрируй находку до стабильного замера.")
        return 3

    # Хранилище дедуплицирует запросы по нормализованному пути, поэтому
    # регистрируем только exploit (в нём есть маркер), иначе сохранится baseline.
    chosen = "exploit" if out["exploit"]["marker_count"] > 0 else "baseline"
    url, status, headers, body = fetched[chosen]
    out["ingested"] = chosen
    out[chosen]["ingest_http"] = ingest(sid, url, status, headers, body)

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = con.execute(
        "select id, method, host, response_status, response_size "
        "from request where session_id=? order by time_created desc limit 4",
        (sid,),
    ).fetchall()
    ids = [r[0] for r in rows]

    print(json.dumps({"session": sid, "requests": rows, "ids": ids, "results": out}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
