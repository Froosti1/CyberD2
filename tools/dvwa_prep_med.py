#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сессия DVWA под заданный уровень (по умолчанию medium).

Делает то же, что dvwa_prep.py, но уровень — аргумент, и проверка идёт
против него, а не против high. Заодно выставляет файл уровня для шима.

    python3 dvwa_prep_med.py [medium|low|high]
"""
import sys
from http.cookiejar import MozillaCookieJar

sys.path.insert(0, "/root")

from dvwa_prescan import DVWA  # noqa: E402

BASE = "http://194.247.183.45:8081"
JAR = "/tmp/c.txt"
LEVEL = (sys.argv[1] if len(sys.argv) > 1 else "medium").lower()
if LEVEL not in ("low", "medium", "high"):
    print("неизвестный уровень: %s" % LEVEL)
    sys.exit(2)


def main():
    d = DVWA(BASE, LEVEL)
    ok = d.login("admin", "password")
    print("login=%s" % ok)
    got = d.s.cookies.get("security")
    print("security=%s (нужно %s)" % (got, LEVEL))
    print("cookie=%s" % d.cookie_header()[:120])
    jar = MozillaCookieJar(JAR)
    for c in d.s.cookies:
        c.expires = 0
        jar.set_cookie(c)
    jar.save(ignore_discard=True, ignore_expires=True)
    print("jar=%s" % JAR)
    import shutil
    shutil.copyfile(JAR, "/tmp/cs_c_jar.golden")
    with open("/tmp/cs_evid_level", "w", encoding="utf-8") as f:
        f.write(LEVEL + "\n")
    with open("/root/level_allow.txt", "w", encoding="utf-8") as f:
        f.write(LEVEL + "\n")
    r = d.req("GET", "/index.php")
    print("index=%s logged_in=%s" % (r.status_code, "Logout" in r.text))
    return 0 if ok and got == LEVEL else 1


if __name__ == "__main__":
    sys.exit(main())
