#!/usr/bin/env python3
"""Retry the price-filter XSS verification across proxy settings and TLS profiles."""
import os
import re

from curl_cffi import requests

BASE = "https://wondertech.ua/cables"
print("env proxies:", {k: v for k, v in os.environ.items() if "PROXY" in k.upper()})

for profile, trust_env in (("chrome124", False), ("chrome120", False), ("safari17_0", False),
                           ("chrome124", True)):
    try:
        s = requests.Session(impersonate=profile, trust_env=trust_env)
        r = s.get(BASE, timeout=45)
        print("%s trust_env=%s -> http=%s bytes=%d cf=%s" % (
            profile, trust_env, r.status_code, len(r.content), r.headers.get("cf-ray")))
        if r.status_code == 200 and len(r.content) > 100000:
            open("/root/engagements/wondertech.ua/evidence/probe-ok.html", "wb").write(r.content)
            print("saved probe-ok.html; title:", (re.search(r"<title>(.*?)</title>", r.text, re.S).group(1)[:80]
                                                  if re.search(r"<title>(.*?)</title>", r.text, re.S) else "?"))
            break
    except Exception as exc:
        print("%s trust_env=%s -> %s" % (profile, trust_env, str(exc)[:140]))
