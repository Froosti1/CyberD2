#!/usr/bin/env python3
"""Diagnose Acunetix login failures with both logout_previous policies."""
import hashlib
import json
import sys
import urllib.request

sys.path.insert(0, "/opt/axmcp")
import server as ax  # noqa: E402

conf = ax.ax_conf()
print("url=%s user_set=%s pass_len=%d" % (conf["url"], bool(conf["user"]), len(conf["pass"])))

for prev in (False, True):
    body = json.dumps({
        "email": conf["user"],
        "password": hashlib.sha256(conf["pass"].encode("utf-8")).hexdigest(),
        "remember_me": True,
        "logout_previous": prev,
    }).encode("utf-8")
    req = urllib.request.Request(conf["url"] + "/api/v1/me/login", data=body,
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    try:
        with ax._opener(conf).open(req, timeout=30) as resp:
            print("logout_previous=%s -> http %s token=%s" % (
                prev, resp.status, bool(resp.headers.get("X-Auth"))))
    except Exception as exc:
        print("logout_previous=%s -> %s" % (prev, str(exc)[:180]))
