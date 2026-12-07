#!/usr/bin/env bash
# P2-2: Cloudflare-capable fetch stack
set -uo pipefail
LOG=/root/p2-cf.log
exec > >(tee -a "$LOG") 2>&1
echo "===== P2-2 start $(date -Is) ====="

export DEBIAN_FRONTEND=noninteractive
python3 -m pip install --break-system-packages -q cloudscraper curl_cffi 2>&1 | tail -5
python3 - <<'PY'
import curl_cffi, cloudscraper
print("[1] curl_cffi", curl_cffi.__version__, "| cloudscraper", cloudscraper.__version__)
PY

if ! command -v curl-impersonate-chrome >/dev/null 2>&1 && ! command -v curl-impersonate >/dev/null 2>&1; then
  cd /tmp
  URL=https://github.com/lexiforest/curl-impersonate/releases/download/v2.3.2/curl-impersonate-v2.3.2.x86_64-linux-gnu.tar.gz
  curl -fsSL --retry 3 -o /tmp/ci.tar.gz "$URL" || { echo "[2] download failed"; }
  if [ -s /tmp/ci.tar.gz ]; then
    mkdir -p /opt/curl-impersonate
    tar xzf /tmp/ci.tar.gz -C /opt/curl-impersonate
    # binaries + shared libs
    find /opt/curl-impersonate -maxdepth 2 -type f -name 'curl-impersonate*' -exec cp -f {} /usr/local/bin/ \;
    find /opt/curl-impersonate -maxdepth 2 -type f -name 'libcurl-impersonate*' -exec cp -f {} /usr/local/lib/ \;
    chmod +x /usr/local/bin/curl-impersonate* 2>/dev/null
    ldconfig
    echo "[2] curl-impersonate installed: $(ls /usr/local/bin/curl-impersonate* 2>/dev/null | tr '\n' ' ')"
  fi
else
  echo "[2] curl-impersonate already present"
fi

cat > /usr/local/bin/cf-fetch <<'PYEOF'
#!/usr/bin/env python3
"""cf-fetch — HTTP client with a real browser TLS fingerprint (curl_cffi).

Use when plain curl/httpx gets 403/429/JS challenge from Cloudflare.
Exit codes: 0 = got a response, 2 = request failed.
"""
import argparse
import re
import sys

from curl_cffi import requests


def strip_html(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", html)
    html = re.sub(r"(?s)<[^>]+>", " ", html)
    html = re.sub(r"&nbsp;?", " ", html)
    html = re.sub(r"[ \t\r\f\v]+", " ", html)
    return re.sub(r"\n\s*\n+", "\n", html).strip()


def main() -> int:
    ap = argparse.ArgumentParser(prog="cf-fetch")
    ap.add_argument("url")
    ap.add_argument("-X", "--method", default="GET")
    ap.add_argument("-d", "--data")
    ap.add_argument("-H", "--header", action="append", default=[])
    ap.add_argument("-o", "--output")
    ap.add_argument("--html", action="store_true", help="print visible text instead of raw HTML")
    ap.add_argument("--impersonate", default="chrome")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("-i", "--include", action="store_true", help="prepend status line and headers")
    ap.add_argument("-L", "--follow", action="store_true", default=True)
    args = ap.parse_args()

    headers = {}
    for h in args.header:
        if ":" in h:
            k, v = h.split(":", 1)
            headers[k.strip()] = v.strip()

    try:
        r = requests.request(
            args.method.upper(),
            args.url,
            data=args.data,
            headers=headers or None,
            impersonate=args.impersonate,
            timeout=args.timeout,
            allow_redirects=args.follow,
        )
    except Exception as exc:  # network/TLS error
        print(f"cf-fetch: request failed: {exc}", file=sys.stderr)
        return 2

    body = r.text
    out = strip_html(body) if args.html else body
    if args.include:
        hdrs = "\n".join(f"{k}: {v}" for k, v in r.headers.items())
        out = f"HTTP {r.status_code}\n{hdrs}\n\n{out}"
    if args.output:
        with open(args.output, "w", encoding="utf-8", errors="replace") as fh:
            fh.write(out)
        print(f"cf-fetch: HTTP {r.status_code}, {len(body)} bytes -> {args.output}", file=sys.stderr)
    else:
        print(out)
        print(f"cf-fetch: HTTP {r.status_code}, {len(body)} bytes", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
PYEOF
chmod 755 /usr/local/bin/cf-fetch
echo "[3] cf-fetch installed"

echo "--- baseline curl ---"
curl -sS -o /dev/null -w 'curl      code=%{http_code} size=%{size_download} time=%{time_total}\n' https://wondertech.ua/ || true
echo "--- cf-fetch ---"
cf-fetch -o /tmp/cf-wondertech.html https://wondertech.ua/ || true
head -c 200 /tmp/cf-wondertech.html 2>/dev/null | tr -d '\n' | cut -c1-160; echo
echo "===== P2-2 done $(date -Is) ====="
