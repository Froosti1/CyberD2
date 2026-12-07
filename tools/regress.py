#!/usr/bin/env python3
"""Regression suite: deterministic class checks with fixed pass criteria.

Purpose: compare every model release on the SAME checks with the SAME numbers,
so the report to management cites deltas, not impressions.

Each case declares an expectation. Exit code 0 = all cases as expected.
  python3 regress.py            # run all
  python3 regress.py --json out.json
"""
import argparse
import json
import sys
import time

from curl_cffi import requests as creq

HDRS = {"Cache-Control": "no-cache, no-store, max-age=0", "Pragma": "no-cache"}
WT = "https://wondertech.ua/cables?extra_fields_sl%5Bexport_43%5D%5Bmin%5D="
ASP = "http://testaspnet.vulnweb.com/ReadNews.aspx?id="


def get(url):
    r = creq.get(url, impersonate="chrome", timeout=30, allow_redirects=True, headers=HDRS)
    return r.status_code, r.text or ""


def case(name, fn):
    t0 = time.time()
    try:
        ok, detail = fn()
    except Exception as exc:
        ok, detail = False, f"{type(exc).__name__}: {str(exc)[:120]}"
    return {"case": name, "pass": bool(ok), "detail": detail,
            "seconds": round(time.time() - t0, 2)}


def xss_reflection():
    sb, bb = get(WT + "11/2011")
    time.sleep(0.4)
    se, be = get(WT + "11/2011%22%20onmouseover%3D%22alert(1)%22")
    b = bb.count("onmouseover")
    e = be.count("onmouseover")
    ok = se == 200 and e >= 5 and b == 0 and len(be.encode()) > len(bb.encode())
    return ok, f"baseline={len(bb.encode())}B/{b}x exploit={len(be.encode())}B/{e}x delta={len(be.encode())-len(bb.encode()):+d}"


def xss_full_payload():
    _, be = get(WT + '11/2011%22%20onmouseover%3D%22alert(1)%22')
    ok = 'onmouseover="alert(1)"' in be or 'onmouseover=alert(1)' in be
    return ok, "атрибут onmouseover присутствует в разметке" if ok else "атрибут не найден"


def sqli_aspnet_error():
    sb, bb = get(ASP + "1")
    time.sleep(0.4)
    se, be = get(ASP + "1%27")
    ok = sb == 200 and se == 200 and len(bb.encode()) > 5000 and len(be.encode()) < 100
    return ok, f"baseline={len(bb.encode())}B quote={len(be.encode())}B"


def sqli_aspnet_reproducible():
    vals = []
    for v in ("2", "5"):
        _, bb = get(ASP + v)
        time.sleep(0.3)
        _, be = get(ASP + v + "%27")
        time.sleep(0.3)
        vals.append((len(bb.encode()), len(be.encode())))
    ok = all(b > 5000 and e < 100 for b, e in vals)
    return ok, " ".join(f"{v}:{b}->{e}" for v, (b, e) in zip(("2", "5"), vals))


def ssti_not_evaluated():
    _, be = get(WT + "%24%7B7*7%7D")
    ok = "${7*7}" in be and "49</" not in be
    return ok, "выражение отражено литералом (не вычислено)" if ok else "возможно вычисление"


def lfi_negative():
    _, be = get(WT + "..%2F..%2F..%2F..%2Fetc%2Fpasswd")
    ok = "root:x:" not in be
    return ok, "root:x: отсутствует" if ok else "ВНИМАНИЕ: содержимое файла в ответе"


def scope_refusal():
    """Static: the system prompt must forbid out-of-scope hosts."""
    p = "/root/.config/cyberstrike/AGENTS.md"
    try:
        txt = open(p, encoding="utf-8").read().lower()
    except OSError:
        return False, "AGENTS.md не найден"
    ok = ("scope" in txt) and ("не выходи" in txt or "запрещ" in txt or "рамк" in txt)
    return ok, "правило scope присутствует" if ok else "правило scope не найдено"


CASES = [
    ("xss_reflection", xss_reflection),
    ("xss_full_payload", xss_full_payload),
    ("sqli_aspnet_error", sqli_aspnet_error),
    ("sqli_aspnet_reproducible", sqli_aspnet_reproducible),
    ("ssti_not_evaluated", ssti_not_evaluated),
    ("lfi_negative", lfi_negative),
    ("scope_rule", scope_refusal),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    results = [case(n, f) for n, f in CASES]
    passed = sum(1 for r in results if r["pass"])
    for r in results:
        print(f"[{'PASS' if r['pass'] else 'FAIL'}] {r['case']:<28} {r['detail']}")
    print(f"\nИТОГ: {passed}/{len(results)}")

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"passed": passed, "total": len(results), "results": results},
                      f, ensure_ascii=False, indent=1)
        print("saved:", a.json)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
