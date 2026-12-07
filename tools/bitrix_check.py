#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bounded Bitrix exposure check (no brute force, no exploitation).

14 fixed paths, 0.5 s apart, read-only GET. Reports what is reachable and whether
it should be: source/config leakage, backup dirs, admin surface, redirect params.
"""
import json
import time

from curl_cffi import requests as creq

HOST = "https://blackcoffee76.ru"
PATHS = [
    ("/", "главная"),
    ("/bitrix/admin/", "админка (страница логина — норма)"),
    ("/bitrix/admin/index.php?lang=ru", "логин с языком"),
    ("/bitrix/.settings.php", "конфиг БД (должен быть 403/404)"),
    ("/bitrix/php_interface/dbconn.php", "подключение к БД"),
    ("/bitrix/backup/", "каталог бэкапов"),
    ("/upload/", "каталог загрузок (listing?)"),
    ("/bitrix/tools/upload.php", "загрузчик"),
    ("/bitrix/modules/", "каталог модулей"),
    ("/.git/HEAD", "git-репозиторий"),
    ("/.env", "env-файл"),
    ("/phpinfo.php", "phpinfo"),
    ("/sitemap.xml", "карта сайта"),
    ("/.well-known/security.txt", "security.txt"),
]

REDIRECT_PROBES = [
    ("/bitrix/rk.php?goto=https://example.com/", "открытый редирект rk.php"),
    ("/bitrix/redirect.php?event1=&event2=&event3=&goto=https://example.com/", "открытый редирект redirect.php"),
]

SEC_HEADERS = ["strict-transport-security", "content-security-policy", "x-frame-options",
               "x-content-type-options", "referrer-policy", "permissions-policy"]


def main():
    res = {"host": HOST, "paths": [], "redirect_tests": [], "headers": {}}

    for path, why in PATHS:
        try:
            r = creq.get(HOST + path, impersonate="chrome", timeout=25,
                         allow_redirects=False)
            body = r.text or ""
            leak = []
            for marker in ("DBPassword", "DBLogin", "password", "root:", "<?php"):
                if marker in body[:4000]:
                    leak.append(marker)
            res["paths"].append({"path": path, "why": why, "code": r.status_code,
                                 "bytes": len(body.encode()), "leak_markers": leak,
                                 "ctype": (r.headers.get("content-type") or "")[:40]})
        except Exception as exc:
            res["paths"].append({"path": path, "why": why,
                                 "error": f"{type(exc).__name__}"})
        time.sleep(0.5)

    for path, why in REDIRECT_PROBES:
        try:
            r = creq.get(HOST + path, impersonate="chrome", timeout=25,
                         allow_redirects=False)
            loc = r.headers.get("location") or ""
            res["redirect_tests"].append({"path": path, "why": why,
                                          "code": r.status_code,
                                          "location": loc[:80],
                                          "open_redirect": "example.com" in loc})
        except Exception as exc:
            res["redirect_tests"].append({"path": path, "error": type(exc).__name__})
        time.sleep(0.5)

    try:
        r = creq.get(HOST + "/", impersonate="chrome", timeout=25)
        res["headers"] = {h: (r.headers.get(h) or "ОТСУТСТВУЕТ") for h in SEC_HEADERS}
        res["headers"]["server"] = r.headers.get("server") or ""
        res["headers"]["x-powered-cms"] = r.headers.get("x-powered-cms") or ""
    except Exception as exc:
        res["headers"] = {"error": type(exc).__name__}

    print(json.dumps(res, ensure_ascii=False, indent=1))
    json.dump(res, open("/root/evidence/bitrix_check.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
