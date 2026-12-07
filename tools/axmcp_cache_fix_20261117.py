#!/usr/bin/env python3
"""Add the missing TOKEN_CACHE global to /opt/axmcp/server.py."""
PATH = "/opt/axmcp/server.py"

src = open(PATH, encoding="utf-8").read()
if "TOKEN_CACHE = {}" in src:
    print("already present")
else:
    marker = "COOKIE_JAR = http.cookiejar.CookieJar()"
    if marker not in src:
        raise SystemExit("marker not found")
    src = src.replace(marker, marker + "\nTOKEN_CACHE = {}", 1)
    open(PATH, "w", encoding="utf-8").write(src)
    print("added TOKEN_CACHE")
