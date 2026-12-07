#!/usr/bin/env python3
"""Replay Acunetix's own requests with my marker and show the element that receives it.

Acunetix only says "reflected inside a tag parameter between double quotes".
That is true both for a rendered text field and for a type="hidden" field, so the
high/cvss 5.3 rating depends on which one it actually is. This takes the raw
request Acunetix recorded, swaps its probe marker for mine, re-sends it through
the working channel and prints the enclosing tag.
"""
import re
import sys
import time

from curl_cffi import requests as cr

sys.path.insert(0, "/opt/axmcp")
import server  # noqa: E402

PROXY = "http://127.0.0.1:9059"
MARK = "wx7q1z"
WANTED = ["Subject", "Price", "extra_fields_sl[export_84][max]",
          "extra_fields_sl[export_43][min]", "task"]


def api(path):
    try:
        return server.ax_api(path)
    except Exception as exc:
        return 0, {"error": str(exc)[:200]}


def all_vulns():
    out, cursor = [], None
    for _ in range(8):
        url = "/api/v1/vulnerabilities?l=100" + ("&c=" + cursor if cursor else "")
        code, data = api(url)
        if code != 200:
            break
        batch = data.get("vulnerabilities") or []
        out.extend(batch)
        pg = data.get("pagination") or {}
        cursor = data.get("next_cursor") or pg.get("next_cursor")
        if not cursor or not batch:
            break
    return [v for v in out if "wondertech" in (v.get("affects_url") or "").lower()]


def split_request(raw):
    text = raw.replace("\r\n", "\r").replace("\n", "\r")
    head, _, body = text.partition("\r\r")
    lines = [x for x in head.split("\r") if x.strip()]
    if not lines:
        return None
    headers = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip()] = v.strip()
    return lines[0], headers, body


def send(first, headers, body):
    m = re.match(r"([A-Z]+) (\S+) HTTP/1\.[01]", first)
    if not m:
        return None, "unparsable request line"
    method, path = m.group(1), m.group(2)
    hdrs = {k: headers[k] for k in
            ("Referer", "Content-Type", "Accept", "Origin", "X-Requested-With")
            if k in headers}
    data = body.encode("latin-1", "replace") if body.strip() else None
    last = ""
    for attempt in range(4):
        try:
            r = cr.request(method, "https://wondertech.ua" + path, headers=hdrs,
                           data=data, impersonate="chrome124",
                           proxies={"http": PROXY, "https": PROXY},
                           timeout=45, allow_redirects=False)
            return (r.status_code, r.content or b""), ""
        except Exception as exc:
            last = "%s: %s" % (type(exc).__name__, str(exc)[:110])
            time.sleep(2 + 2 * attempt)
    return None, last


def sink_tag(html, needle, width=3):
    """All tags that contain the marker, so multi-sink pages are visible."""
    found = []
    pos = 0
    while True:
        idx = html.find(needle, pos)
        if idx < 0:
            break
        start = html.rfind("<", 0, idx)
        end = html.find(">", idx)
        if start >= 0 and end >= 0:
            found.append(re.sub(r"\s+", " ", html[start:end + 1]))
        pos = idx + len(needle)
        if len(found) >= 6:
            break
    return found


vulns = all_vulns()
print("wondertech findings: %d" % len(vulns))
groups = {}
for v in vulns:
    groups.setdefault(v.get("affects_detail") or "(no parameter)", []).append(v)

print("groups available: %s" % ", ".join(sorted(groups)))
print()

for param in WANTED:
    items = groups.get(param) or []
    if not items:
        print("### %s : no such group" % param)
        continue
    v = items[0]
    vid = v.get("vuln_id")
    print("=" * 72)
    print("### %s   vid=%s  (n=%d)" % (param, vid, len(items)))
    code, d = api("/api/v1/vulnerabilities/%s" % vid)
    if code != 200:
        print("  detail failed: %s" % str(d)[:160])
        continue
    raw = d.get("request") or ""
    parsed = split_request(raw)
    if not parsed:
        print("  empty request blob")
        continue
    first, headers, body = parsed
    pat = re.compile(r"[A-Za-z0-9]{3,10}\(\d{3,5}\)")
    first2 = pat.sub(MARK + "()", first)
    body2 = pat.sub(MARK + "()", body)
    print("  original : %s" % first[:160])
    print("  replayed : %s" % first2[:160])
    res, err = send(first2, headers, body2)
    if not res:
        print("  SEND FAILED: %s" % err)
        continue
    status, content = res
    html = content.decode("utf-8", "replace")
    print("  status=%s size=%d  marker x%d" % (status, len(content), html.count(MARK)))
    tags = sink_tag(html, MARK)
    if not tags:
        print("  -> marker not reflected on replay")
        continue
    for t in tags:
        vis = 'type="hidden"' not in t and "type='hidden'" not in t
        print("  sink[%s] %s" % ("VISIBLE" if vis else "HIDDEN", t[:300]))
