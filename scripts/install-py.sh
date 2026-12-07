#!/bin/bash
LOG=/root/py-tools.log
: > $LOG
say(){ echo "[$(date +%H:%M:%S)] $*" >> $LOG; echo "[$(date +%H:%M:%S)] $*"; }

say "=== PYTHON 3.10.12 / pip3 ==="
pip3 --version >> $LOG 2>&1

say "--- обновление pip/setuptools/wheel ---"
pip3 install -q --upgrade pip setuptools wheel >> $LOG 2>&1

pi(){
  name="$1"; pkg="$2"
  if command -v "$name" >/dev/null 2>&1; then say "SKIP $name"; return; fi
  say ">>> $name : $pkg"
  if pip3 install -q --break-system-packages "$pkg" >> $LOG 2>&1; then
    command -v "$name" >/dev/null 2>&1 && say "OK   $name" || say "WARN $name поставлен, CLI не найден"
  else
    say "FAIL $name"
  fi
}

pi arjun      arjun
pi commix     commix
pi ssrfmap    ssrfmap
pi nosqlmap   nosqlmap
pi git-dumper git-dumper
pi paramspider paramspider
pi cloudscraper cloudscraper
pi wafw00f    wafw00f
pi cfscrape   cfscrape

say "--- библиотеки обхода Cloudflare (не CLI, импортируются) ---"
for pkg in curl_cffi tls_client cloudscraper httpx requests cloudflyer; do
  say ">>> py-lib $pkg"
  pip3 install -q --break-system-packages "$pkg" >> $LOG 2>&1 && say "OK   $pkg" || say "FAIL $pkg"
done

say "=== RUBY + GEM (для wpscan) ==="
if ! command -v gem >/dev/null 2>&1; then
  say ">>> ставим ruby через apt"
  DEBIAN_FRONTEND=noninteractive apt-get update -qq >> $LOG 2>&1
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ruby ruby-dev build-essential libcurl4-openssl-dev zlib1g-dev >> $LOG 2>&1
fi
if command -v gem >/dev/null 2>&1; then
  gem --version >> $LOG 2>&1
  say ">>> gem install wpscan (может занять 5-10 мин)"
  if gem install wpscan --no-document >> $LOG 2>&1; then say "OK wpscan"; else say "FAIL wpscan"; fi
else
  say "FAIL ruby/gem не установились"
fi

say "=== CLOUDFLARED ==="
if ! command -v cloudflared >/dev/null 2>&1; then
  say ">>> скачиваем cloudflared"
  curl -fsSL -o /usr/local/bin/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 >> $LOG 2>&1 \
    && chmod +x /usr/local/bin/cloudflared && say "OK cloudflared" || say "FAIL cloudflared"
fi

say "=== CURL-IMPERSONATE ==="
if ! command -v curl-impersonate >/dev/null 2>&1 && ! command -v curl_chrome116 >/dev/null 2>&1; then
  cd /tmp
  URL="https://github.com/lwthiker/curl-impersonate/releases/download/v0.6.1/curl-impersonate-v0.6.1.x86_64-linux-gnu.tar.gz"
  say ">>> качаем $URL"
  if curl -fsSL -o /tmp/ci.tar.gz "$URL" >> $LOG 2>&1; then
    mkdir -p /opt/curl-impersonate && tar xzf /tmp/ci.tar.gz -C /opt/curl-impersonate >> $LOG 2>&1
    for f in /opt/curl-impersonate/curl-*; do
      [ -x "$f" ] && ln -sf "$f" /usr/local/bin/$(basename "$f") 2>/dev/null
    done
    ldconfig >> $LOG 2>&1
    say "OK curl-impersonate: $(ls /opt/curl-impersonate 2>/dev/null | head -5 | tr '\n' ' ')"
  else
    say "FAIL скачивание curl-impersonate (используем curl_cffi)"
  fi
fi

say "=== ИТОГ PY/RB ==="
for t in arjun commix ssrfmap nosqlmap git-dumper paramspider cloudscraper wafw00f wpscan cloudflared curl_chrome116; do
  command -v $t >/dev/null 2>&1 && say "  [OK] $t" || say "  [--] $t"
done
say "=== ГОТОВО ==="
