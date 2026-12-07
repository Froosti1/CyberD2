#!/usr/bin/env python3
"""http_diff — deterministic baseline/exploit comparison for reflected-input tests.

Why it exists: the most expensive failure mode in the night shift was a wrong
"not vulnerable" verdict caused by a cached response, double URL-encoding, or a
missing positive control. This tool makes those three checks mechanical.

Usage:
  http_diff.py --baseline URL --exploit URL [--marker onmouseover] [--param NAME]
               [--control-token zzq123] [--json out.json] [--save-prefix path]

Exit codes: 0 reflected, 1 not reflected, 2 inconclusive (needs positive control).
"""
import argparse
import json
import re
import sys
import time
import uuid

from curl_cffi import requests as creq

NO_CACHE = {
    "Cache-Control": "no-cache, no-store, max-age=0",
    "Pragma": "no-cache",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch(url, tries=2):
    """Fetch with a cache-busting request id; retry once if the body is short."""
    last = None
    for _ in range(tries):
        headers = dict(NO_CACHE)
        headers["X-Request-Id"] = uuid.uuid4().hex
        t0 = time.time()
        r = creq.get(url, impersonate="chrome", timeout=60,
                     allow_redirects=True, headers=headers)
        dt = round(time.time() - t0, 3)
        body = r.text or ""
        last = {"status": r.status_code, "bytes": len(body.encode("utf-8", "replace")),
                "seconds": dt, "body": body, "url": url,
                "headers": {k.lower(): v for k, v in r.headers.items()}}
        if last["bytes"] > 512:
            break
    return last


def count_all(body, needles):
    return {n: body.count(n) for n in needles}


def sink_lines(body, marker, limit=3, width=140):
    out = []
    for m in re.finditer(re.escape(marker), body):
        s = max(0, m.start() - 90)
        frag = body[s:m.start() + width].replace("\n", " ").replace("\r", " ")
        out.append(" ".join(frag.split()))
        if len(out) >= limit:
            break
    return out


def attr_value(lines):
    """Best-effort extraction of the surrounding attribute value for the sink."""
    vals = []
    for ln in lines:
        m = re.search(r'([a-zA-Z_\-:]+)=("([^"]{0,200})"|\'([^\']{0,200})\')', ln)
        if m:
            vals.append((m.group(1), (m.group(3) or m.group(4) or "")[:200]))
    return vals


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--exploit", required=True)
    ap.add_argument("--marker", default="onmouseover")
    ap.add_argument("--marker-extra", default="")
    ap.add_argument("--control-token", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--save-prefix", default="")
    a = ap.parse_args()

    needles = [a.marker] + [m for m in a.marker_extra.split(",") if m]
    b = fetch(a.baseline)
    e = fetch(a.exploit)

    b_counts = count_all(b["body"], needles)
    e_counts = count_all(e["body"], needles)
    delta = e["bytes"] - b["bytes"]
    sinks = sink_lines(e["body"], a.marker)
    attrs = attr_value(sinks)

    verdict, why = "not_reflected", "маркер не появился"
    if any(e_counts.values()) and not any(b_counts.values()):
        verdict, why = "reflected", "маркер есть только в exploit-ответе"
    elif any(e_counts.values()) and any(b_counts.values()):
        verdict, why = "marker_pre exists", "маркер присутствует и в baseline — нужен уникальный маркер"
    elif a.control_token and a.control_token in e["body"]:
        verdict, why = "not_reflected", "положительный контроль дошёл, полезная нагрузка отфильтрована"

    cached = b["bytes"] == e["bytes"] and delta == 0 and not any(e_counts.values())
    if cached:
        verdict = "inconclusive"
        why = "одинаковый размер при непустом payload — вероятен кэш/CDN, перепроверь с уникальным параметром"

    res = {
        "verdict": verdict,
        "reason": why,
        "baseline": {"status": b["status"], "bytes": b["bytes"], "seconds": b["seconds"],
                     "counts": b_counts, "url": b["url"]},
        "exploit": {"status": e["status"], "bytes": e["bytes"], "seconds": e["seconds"],
                    "counts": e_counts, "url": e["url"]},
        "delta_bytes": delta,
        "sinks": sinks,
        "attr_values": attrs,
        "checks": {
            "double_encoded": "%25" in a.exploit and any(x in a.exploit.upper() for x in ("%2522", "%253C")),
            "cache_suspect": cached,
            "same_status": b["status"] == e["status"],
        },
    }

    if a.save_prefix:
        import os
        d0 = os.path.dirname(a.save_prefix)
        if d0:
            os.makedirs(d0, exist_ok=True)
        for name, d in (("baseline", b), ("exploit", e)):
            with open(f"{a.save_prefix}-{name}.html", "w", encoding="utf-8", errors="replace") as f:
                f.write(d["body"])
        res["saved"] = [f"{a.save_prefix}-baseline.html", f"{a.save_prefix}-exploit.html"]

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)

    print(f"verdict={verdict} ({why})")
    print(f"baseline: code={b['status']} bytes={b['bytes']} counts={b_counts} {b['seconds']}s")
    print(f"exploit : code={e['status']} bytes={e['bytes']} counts={e_counts} {e['seconds']}s")
    print(f"delta_bytes={delta:+d} double_encoded={res['checks']['double_encoded']} cache_suspect={cached}")
    for i, s in enumerate(sinks, 1):
        print(f"sink{i}: {s[:220]}")
    for name, val in attrs[:3]:
        print(f"attr: {name}={val!r}")

    return 0 if verdict == "reflected" else (2 if verdict == "inconclusive" else 1)


if __name__ == "__main__":
    sys.exit(main())
