#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Готовит для миссии живую сессию DVWA: admin + уровень high + cookie jar.

Зачем: модель тратит ходы на логин и переключение уровня, а на практике
либо пропускает POST security.php (и весь «high»-прогон идёт на low), либо
теряет cookie и сканирует страницу логина. Здесь сессия создаётся тем же
кодом, что и в детерминированном прескане, и кладётся в /tmp/c.txt —
этот файл виден и хосту, и песочнице bash-инструмента.
"""
import sys

sys.path.insert(0, "/root")

from http.cookiejar import MozillaCookieJar  # noqa: E402

from dvwa_prescan import DVWA  # noqa: E402

BASE = "http://194.247.183.45:8081"
JAR = "/tmp/c.txt"


def main():
    d = DVWA(BASE, "high")
    ok = d.login("admin", "password")
    print("login=%s" % ok)
    print("security=%s" % d.s.cookies.get("security"))
    print("cookie=%s" % d.cookie_header()[:120])
    jar = MozillaCookieJar(JAR)
    for c in d.s.cookies:
        # curl молча отбрасывает строки Netscape-jar с пустым полем expires
        # (сессионные cookie из MozillaCookieJar), поэтому ставим 0.
        c.expires = 0
        jar.set_cookie(c)
    jar.save(ignore_discard=True, ignore_expires=True)
    print("jar=%s" % JAR)
    import shutil
    shutil.copyfile(JAR, "/tmp/cs_c_jar.golden")
    print("golden=/tmp/cs_c_jar.golden")
    r = d.req("GET", "/index.php")
    print("index=%s logged_in=%s"
          % (r.status_code, "Logout" in r.text))
    return 0 if ok and d.s.cookies.get("security") == "high" else 1


if __name__ == "__main__":
    sys.exit(main())
