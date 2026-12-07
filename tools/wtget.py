#!/usr/bin/env python3
import sys, time
from curl_cffi import requests as cr

PROXY = "http://127.0.0.1:9059"
url = sys.argv[1] if len(sys.argv) > 1 else "https://wondertech.ua/"
method = (sys.argv[2] if len(sys.argv) > 2 else "GET").upper()
out = "/tmp/wt_last.html"
last = ""
for i in range(5):
    try:
        r = cr.request(method, url, impersonate="chrome124",
                       proxies={"http": PROXY, "https": PROXY},
                       timeout=40, allow_redirects=False)
        body = r.content or b""
        open(out, "wb").write(body)
        print("STATUS=%s SIZE=%d CTYPE=%s" % (r.status_code, len(body), r.headers.get("content-type", "")))
        if r.headers.get("location"):
            print("LOCATION=%s" % r.headers.get("location"))
        for h in ["server", "cf-cache-status", "set-cookie", "strict-transport-security",
                  "content-security-policy", "x-frame-options", "x-content-type-options",
                  "referrer-policy", "permissions-policy", "x-powered-by"]:
            v = r.headers.get(h)
            if v:
                print("%s: %s" % (h.upper(), v))
        print("SAVED=%s" % out)
        txt = body.decode("utf-8", "replace")
        print("---BODY(first 3000)---")
        print(txt[:3000])
        sys.exit(0)
    except Exception as e:
        last = str(e)[:150]
        print("ATTEMPT %d FAILED: %s" % (i + 1, last), file=sys.stderr)
        time.sleep(3 + 2 * i)
print("FINAL_FAIL %s" % last)
sys.exit(2)
