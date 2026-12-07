#!/bin/bash
# Fix apt sources properly (previous sed used a broken delimiter) and install wpscan.
set -u
LOG=/root/install-wpscan.log
exec >"$LOG" 2>&1
set -x

TS=$(date +%Y%m%d-%H%M%S)
for f in /etc/apt/sources.list /etc/apt/sources.list.d/ubuntu.sources; do
  [ -f "$f" ] || continue
  cp -a "$f" "/root/backup/$(basename "$f").$TS"
  sed -i -E 's#https?://(archive|security)\.ubuntu\.com/ubuntu#http://de.archive.ubuntu.com/ubuntu#g' "$f"
done
grep -h 'URIs' /etc/apt/sources.list.d/ubuntu.sources | head -3

apt-get update -y -o Acquire::Retries=5 -o Acquire::http::Timeout=30 || echo "update rc=$?"
apt-get install -y --no-install-recommends -o Acquire::Retries=5 \
  build-essential ruby-dev libcurl4-openssl-dev zlib1g-dev libxml2-dev libssl-dev pkg-config

if command -v wpscan >/dev/null 2>&1; then
  echo "SKIP wpscan $(wpscan --version 2>&1 | head -1)"
else
  timeout 1200 gem install wpscan --no-document || echo "GEM_FAIL rc=$?"
fi
command -v wpscan && wpscan --version 2>&1 | head -3
echo "WPSCAN_DONE"
